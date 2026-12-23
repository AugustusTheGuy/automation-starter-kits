import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import anyio
import pytest
from mcp import Client

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))


@pytest.fixture()
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_HMAC_SECRET", "test-secret")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_ENDPOINT", raising=False)
    import server as s
    monkeypatch.setattr(s, "LOG_ROOT", tmp_path.resolve())
    (tmp_path / "runs.jsonl").write_text('{"ok": true, "echo": "a"}\n{"ok": false, "error": "x"}\nnot json\n[1]\nnull\n{"ok": true, "echo": "b"}\n')
    return s


def call(s, name, args):
    async def go():
        async with Client(s.mcp) as c:
            r = await c.call_tool(name, args)
            return r
    return anyio.run(go)


def payload(r):
    if getattr(r, "structured_content", None):
        sc = r.structured_content
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    return json.loads(r.content[0].text)


def test_lists_tools(server):
    async def go():
        async with Client(server.mcp) as c:
            return await c.list_tools()
    names = {t.name for t in anyio.run(go).tools}
    assert {"relay_health", "tail_relay_log", "sign_webhook_body", "validate_solana_address", "ask_docs"} <= names


def test_tail_relay_log(server):
    p = payload(call(server, "tail_relay_log", {"path": "runs.jsonl", "n": 2}))
    assert [r.get("echo") for r in p["rows"]] == [None, "b"]
    assert p["total_ok"] == 2 and p["total_failed"] == 1 and p["unparseable_lines"] == 3


def test_tail_rejects_path_escape(server):
    assert "outside" in payload(call(server, "tail_relay_log", {"path": "../../etc/passwd"}))["error"]


def test_sign_matches_go_relay_format(server):
    import hashlib, hmac
    want = "sha256=" + hmac.new(b"test-secret", b'{"text":"hi"}', hashlib.sha256).hexdigest()
    assert payload(call(server, "sign_webhook_body", {"body": '{"text":"hi"}'}))["value"] == want


def test_validate_address(server):
    assert payload(call(server, "validate_solana_address", {"address": "11111111111111111111111111111111"}))["valid"] is True
    assert payload(call(server, "validate_solana_address", {"address": "not-a-key"}))["valid"] is False


def test_ask_docs_offline(server):
    p = payload(call(server, "ask_docs", {"question": "Where are watcher alerts sent for new signatures?"}))
    assert p["outcome"] == "answered" and "Telegram" in p["answer"]


def test_relay_health_blocks_remote_hosts(server):
    assert "localhost" in payload(call(server, "relay_health", {"url": "http://example.com"}))["error"]


def test_relay_health_against_python_relay(server, tmp_path):
    with socket.socket() as so:
        so.bind(("127.0.0.1", 0)); port = so.getsockname()[1]
    p = subprocess.Popen([sys.executable, str(HERE.parent / "webhook-relay" / "glue.py")],
                         env={**os.environ, "PORT": str(port), "OUT_SHEET": str(tmp_path / "o.jsonl")},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", port), 0.2).close(); break
            except OSError:
                time.sleep(0.1)
        r = payload(call(server, "relay_health", {"url": f"http://127.0.0.1:{port}"}))
        assert r["ok"] is True and r["status"] == 200
    finally:
        p.terminate(); p.wait(5)


def test_stdio_transport_end_to_end():
    """Launch the server as a subprocess over stdio, like Claude Desktop or Cursor would."""
    from mcp import StdioServerParameters

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")], env={**os.environ})
        async with Client(params) as c:
            tools = await c.list_tools()
            r = await c.call_tool("validate_solana_address", {"address": "11111111111111111111111111111111"})
            return {t.name for t in tools.tools}, r
    names, r = anyio.run(go)
    assert "ask_docs" in names and payload(r)["valid"] is True
