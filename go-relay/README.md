# go-relay

A Go port of this repo's webhook relay ([`webhook-relay/`](../webhook-relay) in Python, [`java-relay/`](../java-relay) in Spring Boot). The relay itself uses only the standard library; the optional PostgreSQL store uses `pgx`.

Built in December 2026 as a demonstration. It has no production users.

## What it does

- `POST /` accepts a JSON object (body limit 1,000,000 bytes), appends a JSON-lines row to `OUT_SHEET`, and echoes `text` (first 200 characters).
- `GET /health` returns `{"ok":true}`. If the `KILL_FILE` exists, `/` and `/health` return 503 (`/metrics` stays up).
- `RELAY_TOKEN`: optional bearer token for writes (constant-time compare).
- `RELAY_HMAC_SECRET`: optional HMAC-SHA256 body signature in `X-Relay-Signature: sha256=<hex>`, checked with `hmac.Equal`.
- `Idempotency-Key` header: once a request succeeds, a repeated key returns the stored response with `Idempotent-Replay: true` and is not logged or forwarded again. A duplicate that arrives while the first request is still running waits for it. Failures (for example a 502 after the retries) are not stored, so the sender can retry with the same key. Keys expire after 24 h. By default they live in memory (at most 10,000). With `DATABASE_URL` they live in PostgreSQL, so several copies of the relay share them.
- `FORWARD_URL`: optional downstream. Retries on network errors, 429 and 5xx with capped exponential backoff and full jitter (4 attempts by default, `FORWARD_MAX_ATTEMPTS`); other 4xx are not retried. A final failure logs a failure row and returns 502.
- `GET /metrics`: Prometheus counters (requests, accepted, rejected, replays, forward failures, store errors, refused large requests) and a response-time histogram by status code.
- `GET /livez` and `GET /readyz`: probes for Kubernetes. On SIGTERM `/readyz` fails first, the relay keeps serving for `DRAIN_DELAY`, then finishes open requests.
- `MAX_INFLIGHT_BYTES`: cap on the memory held by request bodies (12 MiB). Large requests above it get 429, so unsigned senders cannot exhaust the memory.
- `DATABASE_PASSWORD_FILE`: read again for each new connection, so a rotated password needs no restart.

## Run

```bash
cd go-relay
go run .                      # PORT=8080 by default
curl -XPOST localhost:8080/ -H 'Idempotency-Key: evt-1' -d '{"text":"hi"}'
docker build -t go-relay . && docker run -p 8080:8080 go-relay
```

## Operations

[`ops/`](ops) runs three to eight copies on a local Kubernetes cluster with monitoring and alerts, then breaks them on purpose and measures what senders notice. Start with the [drill results](ops/results/README.md). [`cloud-deploy/aws-eks`](../cloud-deploy/aws-eks) describes the same setup on AWS.

## Tests

```bash
docker run -d --rm -p 55432:5432 -e POSTGRES_PASSWORD=test postgres:17-alpine   # for the store tests
export TEST_DATABASE_URL='postgres://postgres:test@localhost:55432/postgres?sslmode=disable'
go vet ./... && go test -race -cover ./...
```

Without `TEST_DATABASE_URL` the store tests are skipped, except in CI, where that is an error. They cover 60 concurrent duplicates across three replicas reaching the receiver once, takeover after a crash, a claim lost to another replica, a database that is down, and a password that changes while the relay runs.

Table-driven tests cover body validation, the 413 limit, KILL, bearer token, six HMAC cases, idempotent replay, concurrent duplicates, retry after a failed forward, TTL expiry and eviction, forwarding that succeeds on the third attempt, giving up after the retry budget, no retry on 4xx, backoff growth and context cancel, and the metrics output.

## Measured (2026-12-23, Go 1.27, Apple silicon Mac)

`go test -race -cover`: all pass. Statement coverage is 90.6% for `relay` and 93.8% for `relay/pgstore`, the latter against PostgreSQL 17.

## Kubernetes

- Helm chart: [`deploy/helm/go-relay/`](deploy/helm/go-relay). Non-root, read-only root filesystem, no capabilities, separate startup, readiness and liveness probes. Optional: autoscaling, disruption budget, network policy, PostgreSQL store with a migration job, extra volumes for cloud secrets. **It refuses to install more than one replica without a database**, because retries could then be processed twice.
- Plain manifests: [`deploy/k8s/go-relay.yaml`](deploy/k8s/go-relay.yaml), rendered from the chart.
- CI installs the chart on a kind cluster and smoke-tests it, runs two failure drills on k3d, and tests the alert rules.
