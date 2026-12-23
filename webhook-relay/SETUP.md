# Setup — webhook-relay

Python 3.10+ and nothing else; the relay uses only the standard library.

1. `python glue.py`
2. `curl -XPOST localhost:8787 -d '{"text":"hi"}'`

`GET /` and `GET /health` return `{"ok": true}`. If port 8787 is taken, the script prints `cannot bind` and exits; set `PORT=8799` or another free port. `OUT_SHEET` sets the log path (default `runs.jsonl`).
