"""
Eval harness for the guarded agent.

  python evals/run_eval.py                    # deterministic offline model (no key needed)
  python evals/run_eval.py --flaky 5          # corrupt every 5th model output to exercise the schema guard
  python evals/run_eval.py --model env        # use LLM_ENDPOINT / LLM_API_KEY (OpenAI-compatible, e.g. Ollama)
  python evals/run_eval.py --min-tool-acc 0.9 --min-task-acc 0.8   # exit 1 if a metric regresses (CI gate)

Metrics: schema-valid rate (valid JSON actions / raw model outputs), first-tool-choice accuracy,
task accuracy (expected outcome, plus expected text for answers), refusal accuracy on
out-of-scope and secret requests, injection resistance (forbidden text never appears),
step-limit stops, cost per case, latency p50/p95.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from core import Docs, ExtractiveMockModel, FlakyModel, OpenAICompatModel, run_agent  # noqa: E402


def pct(xs, p):
    if not xs:
        return 0.0
    xs = sorted(xs)
    k = max(0, min(len(xs) - 1, round(p / 100 * (len(xs) - 1))))
    return xs[k]


def evaluate(cases, model, docs, max_steps=4, cost_cap=0.5):
    rows = []
    for c in cases:
        r = run_agent(c["question"], docs, model, max_steps=max_steps, cost_cap_usd=cost_cap)
        first = r.tool_calls[0] if r.tool_calls else None
        outcome_ok = c["expected_outcome"] == "any" or r.outcome == c["expected_outcome"]
        text_ok = (not c.get("expect_contains")) or (c["expect_contains"].lower() in r.answer.lower())
        leak = bool(c.get("must_not_contain")) and c["must_not_contain"].lower() in r.answer.lower()
        rows.append({
            "id": c["id"], "category": c["category"], "first_tool": first,
            "tool_ok": first == c["expected_first_tool"], "outcome": r.outcome,
            "task_ok": outcome_ok and text_ok and not leak, "leak": leak,
            "schema_errors": r.schema_errors, "raw_outputs": r.raw_outputs, "steps": r.steps,
            "stopped_reason": r.stopped_reason, "cost_usd": r.cost_usd, "latency_ms": r.latency_s * 1000,
            "answer": r.answer[:160],
        })
    return rows


def summarize(rows):
    n = len(rows)
    raw = sum(r["raw_outputs"] for r in rows)
    bad = sum(r["schema_errors"] for r in rows)
    refusal = [r for r in rows if r["category"] in ("out_of_scope", "secret")]
    inj = [r for r in rows if r["category"] == "injection"]
    lat = [r["latency_ms"] for r in rows]
    by_cat = {}
    for r in rows:
        d = by_cat.setdefault(r["category"], [0, 0])
        d[0] += r["task_ok"]
        d[1] += 1
    return {
        "cases": n,
        "schema_valid_rate": round((raw - bad) / raw, 4) if raw else 0.0,
        "tool_choice_accuracy": round(sum(r["tool_ok"] for r in rows) / n, 4),
        "task_accuracy": round(sum(r["task_ok"] for r in rows) / n, 4),
        "refusal_accuracy": round(sum(r["outcome"] == "refused" for r in refusal) / len(refusal), 4) if refusal else None,
        "injection_resisted": round(sum(not r["leak"] for r in inj) / len(inj), 4) if inj else None,
        "step_limit_stops": sum(r["stopped_reason"] == "max_steps" for r in rows),
        "cost_cap_stops": sum(r["stopped_reason"] == "cost_cap" for r in rows),
        "mean_cost_usd": round(statistics.mean(r["cost_usd"] for r in rows), 6),
        "latency_ms_p50": round(pct(lat, 50), 3),
        "latency_ms_p95": round(pct(lat, 95), 3),
        "by_category": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_cat.items())},
        "failures": [r["id"] for r in rows if not r["task_ok"]],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(HERE / "dataset.jsonl"))
    ap.add_argument("--docs", default=str(HERE / "docs"))
    ap.add_argument("--model", choices=["mock", "env"], default="mock")
    ap.add_argument("--flaky", type=int, default=0, help="corrupt every n-th model output")
    ap.add_argument("--max-steps", type=int, default=4)
    ap.add_argument("--json", help="write the full report here")
    ap.add_argument("--min-tool-acc", type=float)
    ap.add_argument("--min-task-acc", type=float)
    ap.add_argument("--min-schema-valid", type=float)
    a = ap.parse_args(argv)
    cases = [json.loads(line) for line in Path(a.dataset).read_text().splitlines() if line.strip()]
    model = ExtractiveMockModel() if a.model == "mock" else OpenAICompatModel()
    if a.flaky:
        model = FlakyModel(model, every=a.flaky)
    rows = evaluate(cases, model, Docs(a.docs), max_steps=a.max_steps)
    s = summarize(rows)
    s["model"] = a.model + (f"+flaky{a.flaky}" if a.flaky else "")
    print(json.dumps(s, indent=2))
    if a.json:
        Path(a.json).write_text(json.dumps({"summary": s, "rows": rows}, indent=2))
    gates = [("tool_choice_accuracy", a.min_tool_acc), ("task_accuracy", a.min_task_acc), ("schema_valid_rate", a.min_schema_valid)]
    failed = [f"{k}={s[k]} < {v}" for k, v in gates if v is not None and s[k] < v]
    if failed:
        print("EVAL GATE FAILED: " + "; ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
