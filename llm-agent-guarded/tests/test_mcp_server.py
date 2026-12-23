"""mcp_server.py over a real pipe, using the newline-delimited framing that MCP clients speak."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def talk(tmp_path, *lines):
    raw = b"".join((x if isinstance(x, bytes) else json.dumps(x).encode()) + b"\n" for x in lines)
    env = {"PATH": "", "PYTHONPATH": str(ROOT)}  # no LLM_API_KEY: dry run
    p = subprocess.run([sys.executable, str(ROOT / "mcp_server.py")], input=raw, capture_output=True, timeout=30, cwd=tmp_path, env=env)
    assert p.returncode == 0, p.stderr
    return [json.loads(line) for line in p.stdout.splitlines()]


def req(i, method, **params):
    return {"jsonrpc": "2.0", "id": i, "method": method, "params": params}


def test_session_answers_requests_but_not_notifications(tmp_path):
    out = talk(tmp_path, req(1, "initialize"), {"jsonrpc": "2.0", "method": "notifications/initialized"}, req(2, "ping"),
               req(3, "tools/list"), req(4, "tools/call", name="ask_docs", arguments={"question": "line\nbreak?"}))
    assert [m["id"] for m in out] == [1, 2, 3, 4]
    assert out[0]["result"]["serverInfo"]["name"] == "guarded-agent"
    assert [t["name"] for t in out[2]["result"]["tools"]] == ["ask_docs"]
    assert "[dry]" in json.loads(out[3]["result"]["content"][0]["text"])["answer"]


def test_errors_are_json_rpc_errors_and_do_not_end_the_session(tmp_path):
    out = talk(tmp_path, b"not json", b"\xff\xfe", b"[1]", req(5, "no/such"), req(6, "tools/call", name="rm"), req(7, "ping"))
    assert [m.get("error", {}).get("code") for m in out] == [-32700, -32700, -32600, -32601, -32602, None]
    assert out[-1] == {"jsonrpc": "2.0", "id": 7, "result": {}}
