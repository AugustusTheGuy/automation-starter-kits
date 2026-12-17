"""Minimal MCP stdio server for the guarded agent.

Tools call the local dry-run path unless LLM_API_KEY is already set.
This process does not approve a spend by itself. REQUIRE_APPROVE defaults
to off here so a non-interactive client can receive the dry-run string.
"""
import json
import os
import sys

os.environ.setdefault("REQUIRE_APPROVE", "0")

from agent import run  # noqa: E402


def _reply(msg_id, result):
    body = json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": result}).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    sys.stdout.buffer.flush()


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
    method = msg.get("method")
    msg_id = msg.get("id")
    if method == "initialize":
        _reply(msg_id, {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "guarded-agent", "version": "0.1.0"}})
    elif method == "tools/list":
        _reply(msg_id, _tools())
    elif method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "ask_docs":
            _reply(msg_id, {"content": [{"type": "text", "text": "unknown tool"}], "isError": True})
            return
        result = run(str(args.get("question") or ""), str(args.get("docs_dir") or "docs"))
        _reply(msg_id, {"content": [{"type": "text", "text": json.dumps(result)}]})
    elif msg_id is not None:
        _reply(msg_id, {})


def serve():
    buf = b""
    while True:
        chunk = sys.stdin.buffer.read(1)
        if not chunk:
            return
        buf += chunk
        while b"\r\n\r\n" in buf:
            head, rest = buf.split(b"\r\n\r\n", 1)
            length = 0
            for line in head.decode("ascii", "replace").split("\r\n"):
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1].strip())
            if len(rest) < length:
                buf = head + b"\r\n\r\n" + rest
                break
            raw, buf = rest[:length], rest[length:]
            try:
                handle(json.loads(raw.decode()))
            except json.JSONDecodeError:
                continue


if __name__ == "__main__":
    serve()
