"""Consume relay-events and insert into ClickHouse in batches; commit offsets only after a successful insert.

  python -m lab.sink --bootstrap localhost:9092 --clickhouse localhost
"""
from __future__ import annotations

import argparse

from lab.events import COLUMNS, TOPIC, to_row


def drain(consumer, insert, batch_size: int = 500, max_batches: int | None = None, timeout: float = 1.0) -> int:
    """Poll messages, insert in batches, then commit. At-least-once: a failed insert is not committed."""
    total, batches = 0, 0
    while max_batches is None or batches < max_batches:
        msgs = consumer.consume(num_messages=batch_size, timeout=timeout)
        rows = []
        for m in msgs:
            if m.error():
                continue
            try:
                rows.append(to_row(m.value()))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # poison message: skip (a real system would dead-letter it)
        if rows:
            insert(rows)
            total += len(rows)
        if any(not m.error() for m in msgs):  # also moves past a batch of only poison messages
            consumer.commit(asynchronous=False)
        batches += 1
    return total


def main():
    from confluent_kafka import Consumer
    import clickhouse_connect

    ap = argparse.ArgumentParser()
    ap.add_argument("--bootstrap", default="localhost:9092")
    ap.add_argument("--clickhouse", default="localhost")
    ap.add_argument("--max-batches", type=int, default=None, help="stop after N polls (for smoke tests)")
    a = ap.parse_args()
    ch = clickhouse_connect.get_client(host=a.clickhouse, database="default")
    c = Consumer({"bootstrap.servers": a.bootstrap, "group.id": "relay-sink", "enable.auto.commit": False,
                  "auto.offset.reset": "earliest"})
    c.subscribe([TOPIC])
    n = drain(c, lambda rows: ch.insert("relay_events", rows, column_names=COLUMNS), max_batches=a.max_batches)
    print(f"inserted {n} rows")
    c.close()


if __name__ == "__main__":
    main()
