"""Minimal MCP stdio server for the guarded agent, without the MCP SDK.

The stdio transport is newline-delimited JSON-RPC 2.0: one message per line on stdin and
stdout, and nothing else on stdout. ../kit-mcp-server is the fuller, SDK-based server.

Tools call the local dry-run path unless LLM_API_KEY is already set.
This process does not approve a spend by itself. REQUIRE_APPROVE defaults
to off here so a non-interactive client can receive the dry-run string.
"""
import json
import os
import sys

os.environ.setdefault("REQUIRE_APPROVE", "0")

from agent import run  # noqa: E402


PROTOCOL_VERSION = "2024-11-05"


def _write(message):
    # json.dumps escapes newlines inside strings, so a message is always exactly one line.
    sys.stdout.buffer.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
    sys.stdout.buffer.flush()


def _reply(msg_id, result):
    _write({"id": msg_id, "result": result})


def _error(msg_id, code, text):
    _write({"id": msg_id, "error": {"code": code, "message": text}})


def _tools():
    return {
        "tools": [
            {
                "name": "ask_docs",
                "description": "Answer from local .txt docs. Dry-run unless LLM_API_KEY is set. Does not approve spending.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "docs_dir": {"type": "string"},
                    },
                    "required": ["question"],
                },
            }
        ]
    }


def handle(msg):
    if not isinstance(msg, dict) or not isinstance(msg.get("method"), str):
        _error(None, -32600, "invalid request")
        return
    if "id" not in msg:
        return  # a notification never gets a response
    method, msg_id = msg["method"], msg["id"]
    params = msg.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        _reply(msg_id, {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
                        "serverInfo": {"name": "guarded-agent", "version": "0.1.0"}})
    elif method == "ping":
        _reply(msg_id, {})
    elif method == "tools/list":
        _reply(msg_id, _tools())
    elif method == "tools/call":
        if params.get("name") != "ask_docs":
            _error(msg_id, -32602, "unknown tool")
            return
        args = params.get("arguments")
        args = args if isinstance(args, dict) else {}
        try:
            result = run(str(args.get("question") or ""), str(args.get("docs_dir") or "docs"))
        except Exception as e:
            _reply(msg_id, {"content": [{"type": "text", "text": f"ask_docs failed: {type(e).__name__}"}], "isError": True})
            return
        _reply(msg_id, {"content": [{"type": "text", "text": json.dumps(result)}]})
    else:
        _error(msg_id, -32601, f"method not found: {method}")


def serve():
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except (ValueError, RecursionError):
            _error(None, -32700, "parse error")
            continue
        handle(msg)


if __name__ == "__main__":
    serve()
