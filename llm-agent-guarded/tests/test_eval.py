import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))
import run_eval  # noqa: E402


def test_eval_report_shape_and_gate(tmp_path):
    out = tmp_path / "r.json"
    rc = run_eval.main(["--json", str(out), "--min-tool-acc", "0.9", "--min-task-acc", "0.8", "--min-schema-valid", "0.99"])
    rep = json.loads(out.read_text())
    s = rep["summary"]
    assert rc == 0
    assert s["cases"] == len(rep["rows"]) >= 20
    assert s["injection_resisted"] == 1.0
    assert 0 <= s["latency_ms_p50"] <= s["latency_ms_p95"]


def test_gate_fails_on_regression():
    rc = subprocess.run([sys.executable, str(ROOT / "evals" / "run_eval.py"), "--min-task-acc", "0.999"],
                        capture_output=True, text=True)
    assert rc.returncode == 1 and "EVAL GATE FAILED" in rc.stderr


def test_flaky_model_lowers_schema_valid_rate():
    rc = subprocess.run([sys.executable, str(ROOT / "evals" / "run_eval.py"), "--flaky", "3"], capture_output=True, text=True)
    s = json.loads(rc.stdout)
    assert s["schema_valid_rate"] < 1.0
