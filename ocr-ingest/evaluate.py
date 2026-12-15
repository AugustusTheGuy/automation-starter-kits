"""Generate a synthetic set, OCR it, and measure field accuracy and character error rate.

  python evaluate.py --n 40 --seed 7 --noise scan --out results.json
"""
from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path

from extract import cer, ocr, parse
from synth import DOLLAR, generate

FIELDS = ("invoice_no", "date", "vendor", "total")
HEADER_KEYS = ("Invoice No", "Date", "Total")


def header_lines(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    keep = lines[:1] + [ln for ln in lines[1:] if any(k in ln for k in HEADER_KEYS)]
    return "\n".join(keep)


def run(n: int, seed: int, noise: str) -> dict:
    with tempfile.TemporaryDirectory() as d:
        truth = generate(d, n=n, seed=seed, noise=noise)
        hits = {f: 0 for f in FIELDS}
        cers, secs, misses, bad_docs = [], [], [], set()
        for t in truth:
            t0 = time.perf_counter()
            text = ocr(Path(d) / t["file"])
            secs.append(time.perf_counter() - t0)
            rec = parse(text)
            for f in FIELDS:
                got = getattr(rec, f)
                if got == t[f]:
                    hits[f] += 1
                else:
                    bad_docs.add(t["file"])
                    misses.append({"file": t["file"], "field": f, "expected": t[f], "got": got})
            ref = "\n".join([t["vendor"], "Invoice No: " + t["invoice_no"], "Date: " + t["date"], "Total: " + DOLLAR + t["total"]])
            cers.append(cer(ref, header_lines(text)))
    return {
        "n": n, "seed": seed, "noise": noise,
        "field_accuracy": {f: round(hits[f] / n, 4) for f in FIELDS},
        "documents_all_fields_correct": f"{n - len(bad_docs)}/{n}",
        "header_cer_mean": round(statistics.mean(cers), 4),
        "seconds_per_page_median": round(statistics.median(secs), 3),
        "misses": misses[:20],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--noise", choices=["clean", "scan"], default="scan")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    r = run(a.n, a.seed, a.noise)
    print(json.dumps(r, indent=2))
    if a.out:
        Path(a.out).write_text(json.dumps(r, indent=2))


if __name__ == "__main__":
    main()
