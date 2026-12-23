# pipeline-lab

A local lab that moves relay events through Kafka into ClickHouse and runs the agent's human approval gate as a Temporal workflow.

Built in December 2026 as a demonstration. The docker-compose stack runs end to end in CI (job `pipeline-lab-compose`); it has not been run locally. This is a lab, not production infrastructure.

```text
relay JSON-lines log ──producer──▶ Redpanda topic relay-events ──sink──▶ ClickHouse relay_events
                                                                           └─ MV ▶ relay_events_per_minute
agent question ──▶ Temporal ApprovalWorkflow: draft (activity) ─▶ wait for approve/reject signal or timeout ─▶ publish (activity)
```

## Files

| File | What it is |
|---|---|
| `compose.yaml` | Redpanda (Kafka API) on 9092, ClickHouse 24.8 on 8123 (loads `clickhouse/schema.sql`), Temporal dev server on 7233 with the Web UI on 8233. |
| `clickhouse/schema.sql` | `relay_events` MergeTree partitioned by month, ordered by `(source, ts)`; `relay_events_per_minute` SummingMergeTree fed by a materialized view (events, failed, retried per source per minute). |
| `lab/producer.py` | Publishes a relay log to `relay-events` with an idempotent producer (`acks=all`); message key = idempotency key, else source. |
| `lab/sink.py` | Consumer → batched ClickHouse inserts; offsets are committed only after a successful insert (at-least-once); unusable messages are skipped. |
| `lab/approval.py` | Temporal `ApprovalWorkflow`: `draft_answer` activity (runs the guarded agent from `llm-agent-guarded`), waits for an `approve`/`reject` signal with a timeout, then `publish_answer`; activities retry with exponential backoff; a `pending` query. |
| `tests/` | 12 tests (below). |

## Run the lab (needs Docker)

```bash
cd pipeline-lab
docker compose up -d --wait
pip install -r requirements.txt
python -m lab.producer fixtures/runs.jsonl --source go-relay
python -m lab.sink --max-batches 5
curl 'localhost:8123/?query=SELECT+source,minute,events,failed+FROM+relay_events_per_minute+FINAL'
python -m lab.approval worker      # then start ApprovalWorkflow from the Temporal UI or a client and send it a signal
```

## Measured (Linux box, Python 3.13, 2026-12-23)

`python -m pytest -q`: 12 passed.

- Producer and sink logic with fake Kafka clients: bad log lines skipped, partition keys, undelivered events reported, batching, commit-after-insert, moving past poison messages, and no commit when the insert fails.
- `clickhouse/schema.sql` executed in **chdb 4.5.1** (embedded ClickHouse engine): four inserted events produced the expected per-minute rollup through the materialized view.
- `ApprovalWorkflow` in Temporal's **time-skipping test server** (temporalio 1.38.0): approve → published, reject → rejected, no decision for 24 h of workflow time → expired, secret question → refused before waiting.

In CI, `pipeline-lab-compose` starts Redpanda, ClickHouse and the Temporal dev server, produces and sinks the three fixture events, and checks the ClickHouse rollup. The approval workflow is tested only against the test server.
