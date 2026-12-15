# kit-mcp-server

An MCP (Model Context Protocol) server that exposes a few of this repo's kits as tools, built on the official MCP Python SDK (`mcp` 2.x, `MCPServer`).

Built in December 2026 as a demonstration. It has no production users.

## Tools

All read-only. No private keys, no wallet access, no outbound calls except `relay_health` to localhost and `ask_docs` when you configure a model endpoint.

| Tool | What it does | Backed by |
|---|---|---|
| `relay_health(url)` | `GET /health` on a local relay. Non-localhost URLs are refused. | `webhook-relay/`, `java-relay/`, `go-relay/` |
| `tail_relay_log(path, n)` | Last n rows (max 200) of a relay JSON-lines log, with ok/failed/unparseable counts. Paths outside `RELAY_LOG_ROOT` are refused. | relay log format |
| `sign_webhook_body(body)` | HMAC-SHA256 `X-Relay-Signature` value for go-relay. The secret is read from the server's `RELAY_HMAC_SECRET` env var, never passed as an argument. | `go-relay/` |
| `validate_solana_address(address)` | Base58 + 32-byte public key check. No RPC call. | `solana-paper-dashboard/` |
| `ask_docs(question)` | The guarded, schema-validated agent loop over the kit docs. Offline model unless `LLM_API_KEY`/`LLM_ENDPOINT` is set. | `llm-agent-guarded/core.py` |

## Run

```bash
cd kit-mcp-server
pip install -r requirements.txt
python server.py            # stdio transport
```

Claude Desktop (`claude_desktop_config.json`) or Cursor (`.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "automation-starter-kits": {
      "command": "python",
      "args": ["/absolute/path/to/automation-starter-kits/kit-mcp-server/server.py"],
      "env": { "RELAY_LOG_ROOT": "/absolute/path/to/relay/logs" }
    }
  }
}
```

## Tests

`python -m pytest -q` runs 9 tests: tool listing, each tool through an in-process MCP client, path-escape and remote-host refusals, `relay_health` against a real Python relay started on a free port, and one end-to-end test that launches `server.py` as a subprocess over the stdio transport.

## Measured (Linux box, Python 3.13, mcp 2.3.0, 2026-12-14)

`python -m pytest -q`: 9 passed in 1.46 s.
