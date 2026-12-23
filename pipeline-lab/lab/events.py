"""Pure helpers shared by the producer, the consumer sink and the tests."""
from __future__ import annotations

import json
from datetime import datetime, timezone

TOPIC = "relay-events"


def _attempts(value) -> int:
    """relay_events.attempts is a UInt8; a missing or odd value counts as one attempt."""
    return max(1, min(value, 255)) if isinstance(value, int) else 1


def to_event(row: dict, source: str, now: datetime | None = None) -> dict:
    """Normalise one relay JSON-lines row into the event published on the topic."""
    ts = row.get("ts") or (now or datetime.now(timezone.utc)).isoformat()
    return {
        "ts": ts,
        "source": source,
        "ok": 1 if row.get("ok") else 0,
        "attempts": _attempts(row.get("attempts")),
        "idempotency_key": str(row.get("idempotency_key") or ""),
        "error": str(row.get("error") or "")[:200],
    }


def key_for(event: dict) -> bytes:
    """Partition key: idempotency key if present (keeps retries of one event in order), else source."""
    return (event["idempotency_key"] or event["source"]).encode()


def encode(event: dict) -> bytes:
    return json.dumps(event, separators=(",", ":")).encode()


def to_row(value: bytes) -> tuple:
    """Kafka message value -> ClickHouse row in relay_events column order."""
    e = json.loads(value)
    ts = datetime.fromisoformat(e["ts"].replace("Z", "+00:00"))
    return (ts, e["source"], int(e["ok"]), int(e["attempts"]), e["idempotency_key"], e["error"])


COLUMNS = ["ts", "source", "ok", "attempts", "idempotency_key", "error"]
