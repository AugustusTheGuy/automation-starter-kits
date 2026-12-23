"""Publish a relay JSON-lines log to the relay-events topic.

  python -m lab.producer ../go-relay/runs.jsonl --source go-relay --bootstrap localhost:9092
"""
from __future__ import annotations

import argparse
import json

from confluent_kafka import Producer

from lab.events import TOPIC, encode, key_for, to_event


def publish(path: str, source: str, producer) -> int:
    n = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            ev = to_event(row, source)
            producer.produce(TOPIC, key=key_for(ev), value=encode(ev))
            n += 1
    undelivered = producer.flush(10)
    if undelivered:
        raise RuntimeError(f"{undelivered} of {n} events were not delivered within 10 s")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--source", default="go-relay")
    ap.add_argument("--bootstrap", default="localhost:9092")
    a = ap.parse_args()
    p = Producer({"bootstrap.servers": a.bootstrap, "enable.idempotence": True, "acks": "all"})
    print(f"published {publish(a.log, a.source, p)} events to {TOPIC}")


if __name__ == "__main__":
    main()
