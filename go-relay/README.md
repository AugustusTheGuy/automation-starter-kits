# go-relay

A Go port of this repo's webhook relay ([`webhook-relay/`](../webhook-relay) in Python, [`java-relay/`](../java-relay) in Spring Boot). Standard library only.

Built in December 2026 as a demonstration. It has no production users.

## What it does

- `POST /` accepts a JSON object (body limit 1,000,000 bytes), appends a JSON-lines row to `OUT_SHEET`, and echoes `text` (first 200 characters).
- `GET /health` returns `{"ok":true}`. If the `KILL_FILE` exists, every route returns 503.
- `RELAY_TOKEN`: optional bearer token for writes (constant-time compare).
- `RELAY_HMAC_SECRET`: optional HMAC-SHA256 body signature in `X-Relay-Signature: sha256=<hex>`, checked with `hmac.Equal`.
- `Idempotency-Key` header: a repeated key returns the stored response with `Idempotent-Replay: true` and is not logged or forwarded again. Keys expire after 24 h; the map is capped at 10,000 keys.
- `FORWARD_URL`: optional downstream. Retries on network errors, 429 and 5xx with capped exponential backoff and full jitter (4 attempts by default, `FORWARD_MAX_ATTEMPTS`); other 4xx are not retried. A final failure logs a failure row and returns 502.
- `GET /metrics`: Prometheus text counters (requests, accepted, rejected, replays, forward failures).
- Graceful shutdown on SIGTERM.

## Run

```bash
cd go-relay
go run .                      # PORT=8080 by default
curl -XPOST localhost:8080/ -H 'Idempotency-Key: evt-1' -d '{"text":"hi"}'
docker build -t go-relay . && docker run -p 8080:8080 go-relay
```

## Tests

```bash
go vet ./... && go test -race -cover ./...
```

Table-driven tests cover body validation, the 413 limit, KILL, bearer token, six HMAC cases, idempotent replay, TTL expiry and eviction, forwarding that succeeds on the third attempt, giving up after the retry budget, no retry on 4xx, backoff growth and context cancel, and the metrics output.

## Measured (on a Linux box, 2026-12-14, Go 1.27.3)

- `go test -race -cover ./relay`: 12 test functions plus subtests, all passing; 88.1% statement coverage of the `relay` package.
- Local run of the binary with `RELAY_HMAC_SECRET` set, checked with curl: `/health` 200; a signed POST with `Idempotency-Key: evt-1` returned 200; the same request again returned 200 with `Idempotent-Replay: true`; an unsigned POST returned 401 `bad signature`; `/metrics` then showed 3 requests, 1 accepted, 1 rejected, 1 replay.
- The Docker image was not built on that box (no Docker there). CI builds it and smoke-tests it (`.github/workflows/ci.yml`, job `go`).
