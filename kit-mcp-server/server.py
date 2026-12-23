"""
MCP server exposing a few of this repo's kits as tools (official MCP Python SDK, v2 MCPServer).

Tools (all read-only, no keys):
  relay_health(url)              GET <relay>/health on a local relay (webhook-relay, java-relay or go-relay)
  tail_relay_log(path, n)        last n JSON-lines rows of a relay log, with counts of ok/failed rows
  sign_webhook_body(body)        HMAC-SHA256 signature in the go-relay X-Relay-Signature format,
                                 using RELAY_HMAC_SECRET from the server's environment (never a tool argument)
  validate_solana_address(addr)  base58 + 32-byte check from solana-paper-dashboard (no RPC call)
  ask_docs(question)             the guarded agent loop from llm-agent-guarded over its docs folder,
                                 offline model unless LLM_API_KEY/LLM_ENDPOINT is set

Run over stdio:  python server.py
"""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import os
import sys
from collections import deque
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "llm-agent-guarded"))
from core import Docs, model_from_env, run_agent  # noqa: E402


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_dash = _load(ROOT / "solana-paper-dashboard" / "agent_gui.py", "kit_dashboard")
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
LOG_ROOT = Path(os.getenv("RELAY_LOG_ROOT", ".")).resolve()

mcp = MCPServer("automation-starter-kits")


@mcp.tool()
def relay_health(url: str = "http://127.0.0.1:8080") -> dict:
    """Check a local webhook relay's /health endpoint. Only localhost URLs are allowed."""
    u = httpx.URL(url)
    if u.host not in ALLOWED_HOSTS or u.scheme not in ("http", "https"):
        return {"ok": False, "error": "only http(s) on localhost is allowed"}
    try:
        r = httpx.get(str(u.copy_with(path="/health")), timeout=3)
    except httpx.HTTPError as e:
        return {"ok": False, "error": type(e).__name__}
    return {"ok": r.status_code == 200, "status": r.status_code, "body": r.text[:200]}


@mcp.tool()
def tail_relay_log(path: str = "runs.jsonl", n: int = 20) -> dict:
    """Return the last n rows (max 200) of a relay JSON-lines log inside RELAY_LOG_ROOT."""
    p = (LOG_ROOT / path).resolve()
    if LOG_ROOT not in p.parents and p != LOG_ROOT:
        return {"error": "path outside RELAY_LOG_ROOT"}
    if not p.is_file():
        return {"error": "log not found"}
    n = max(1, min(int(n), 200))
    rows, bad = deque(maxlen=n), 0
    ok = failed = 0
    with p.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                row = None
            if not isinstance(row, dict):  # valid JSON that is not an object is not a relay row either
                bad += 1
                continue
            ok += bool(row.get("ok"))
            failed += not row.get("ok")
            rows.append(row)
    return {"rows": list(rows), "total_ok": ok, "total_failed": failed, "unparseable_lines": bad}


@mcp.tool()
def sign_webhook_body(body: str) -> dict:
    """Sign a request body for go-relay (X-Relay-Signature). The secret comes from RELAY_HMAC_SECRET."""
    secret = os.getenv("RELAY_HMAC_SECRET", "")
    if not secret:
        return {"error": "RELAY_HMAC_SECRET is not set on the server"}
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return {"header": "X-Relay-Signature", "value": f"sha256={sig}"}


@mcp.tool()
def validate_solana_address(address: str) -> dict:
    """Check that a string is a valid base58 Solana public key (32 bytes). No network call."""
    return {"address": address, "valid": bool(_dash.valid_pubkey(address.strip()))}


@mcp.tool()
def ask_docs(question: str) -> dict:
    """Answer from the kit docs with the guarded agent (schema-validated tool loop, step limit, cost cap)."""
    docs = Docs(os.getenv("DOCS_DIR", str(ROOT / "llm-agent-guarded" / "evals" / "docs")))
    r = run_agent(question, docs, model_from_env())
    return {"outcome": r.outcome, "answer": r.answer, "sources": r.sources,
            "tool_calls": r.tool_calls, "cost_usd": r.cost_usd}


if __name__ == "__main__":
    mcp.run()
