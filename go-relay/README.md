# go-relay

A Go port of this repo's webhook relay ([`webhook-relay/`](../webhook-relay) in Python, [`java-relay/`](../java-relay) in Spring Boot). Standard library only.

Built in December 2026 as a demonstration. It has no production users.

## What it does

- `POST /` accepts a JSON object (body limit 1,000,000 bytes), appends a JSON-lines row to `OUT_SHEET`, and echoes `text` (first 200 characters).
- `GET /health` returns `{"ok":true}`. If the `KILL_FILE` exists, `/` and `/health` return 503 (`/metrics` stays up).
- `RELAY_TOKEN`: optional bearer token for writes (constant-time compare).
- `RELAY_HMAC_SECRET`: optional HMAC-SHA256 body signature in `X-Relay-Signature: sha256=<hex>`, checked with `hmac.Equal`.
- `Idempotency-Key` header: once a request succeeds, a repeated key returns the stored response with `Idempotent-Replay: true` and is not logged or forwarded again. A duplicate that arrives while the first request is still running waits for it. Failures (for example a 502 after the retries) are not stored, so the sender can retry with the same key. Keys expire after 24 h; the map is capped at 10,000 keys.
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

Table-driven tests cover body validation, the 413 limit, KILL, bearer token, six HMAC cases, idempotent replay, concurrent duplicates, retry after a failed forward, TTL expiry and eviction, forwarding that succeeds on the third attempt, giving up after the retry budget, no retry on 4xx, backoff growth and context cancel, and the metrics output.

## Measured (on a Linux box, 2026-12-14, Go 1.27.3)

- `go test -race -cover ./relay` (rerun 2026-12-23, Go 1.27.5): 15 test functions plus subtests, all passing; 88.2% statement coverage of the `relay` package.
- Local run of the binary with `RELAY_HMAC_SECRET` set, checked with curl: `/health` 200; a signed POST with `Idempotency-Key: evt-1` returned 200; the same request again returned 200 with `Idempotent-Replay: true`; an unsigned POST returned 401 `bad signature`; `/metrics` then showed 3 requests, 1 accepted, 1 rejected, 1 replay.
- The Docker image was not built on that box (no Docker there). CI builds it and smoke-tests it (`.github/workflows/ci.yml`, job `go`).

## Kubernetes

- Helm chart: [`deploy/helm/go-relay/`](deploy/helm/go-relay) — Deployment (non-root UID 65532, read-only root filesystem, all capabilities dropped, seccomp RuntimeDefault, readiness/liveness on `/health`, `emptyDir` for the log), Service, ConfigMap, optional `existingSecret` for `RELAY_HMAC_SECRET`/`RELAY_TOKEN`, Prometheus scrape annotations, config-checksum rollout.
- Plain manifests: [`deploy/k8s/go-relay.yaml`](deploy/k8s/go-relay.yaml), rendered from the chart.
- CI job `k8s-kind` builds the image, creates a kind cluster, installs the chart, waits for rollout, and smoke-tests health, POST, idempotent replay and metrics through the Service.

The idempotency store is in memory per pod, so with more than one replica a repeated key can land on a different pod. A shared store (e.g. Redis or Postgres) would be needed before scaling out.

Measured on the box (2026-12-14): `helm lint` (Helm 3.16.4) 0 failures; `kubeconform -strict` 3 of 3 resources valid, both with and without `existingSecret`. No cluster was run on the box (no Docker); the kind deployment runs only in CI.
