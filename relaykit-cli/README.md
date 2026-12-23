# relaykit

A small, dependency-free Python CLI for the webhook relays in [automation-starter-kits](https://github.com/AugustusTheGuy/automation-starter-kits) (`go-relay`, `java-relay`, `webhook-relay`).

Built in December 2026 as a demonstration. It is packaged and ready for PyPI but **not published**.

```text
relaykit sign   --data '{"text":"hi"}'                       # X-Relay-Signature value (secret from RELAY_HMAC_SECRET)
relaykit verify --data '{"text":"hi"}' --signature sha256=…  # exit 1 if it does not match
relaykit send   http://127.0.0.1:8080/ --data '{"text":"hi"}' --sign --idempotency-key evt-1 --retries 4
relaykit stats  runs.jsonl [--json]                          # ok / failed / retried / unparseable counts, top errors
```

- Secrets and bearer tokens are read from environment variables, never from arguments.
- `send` retries network errors, 429 and 5xx with capped exponential backoff and jitter; other 4xx fail immediately.
- Exit codes: 0 ok, 1 failure, 2 usage error.

## Install from source

```bash
cd relaykit-cli
pip install .            # or: pip install -e ".[test]" && python -m pytest -q
```

## Measured (Linux box, Python 3.13, 2026-12-14; tests rerun 2026-12-23)

- `python -m pytest -q`: 11 passed (sign/verify against the go-relay format, a non-ASCII signature, missing-secret and other usage errors, backoff caps, retry on 503/500 then success with the idempotency key on every attempt, no retry on 401, giving up on an unreachable port, retry after a truncated response, log stats, a send to the real Python relay).
- `python -m build` produced `relaykit-0.1.0-py3-none-any.whl` and `relaykit-0.1.0.tar.gz`; `twine check` PASSED for both.
- The wheel installed into a clean virtualenv. Against a local `go-relay` with `RELAY_HMAC_SECRET` set, `relaykit send --sign` returned 200 on the first attempt, an unsigned send returned 401 `bad signature` with exit code 1, and `relaykit stats` reported 1 row, 1 ok, 1 with an idempotency key.

## Publishing (not done)

To publish, the package owner would create a PyPI project (ideally with Trusted Publishing for this repo), then run `python -m build && twine upload dist/*`. The name `relaykit` must be checked for availability on PyPI first.
