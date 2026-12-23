import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from lab.events import encode, key_for, to_event, to_row
from lab.producer import publish
from lab.sink import drain

HERE = Path(__file__).resolve().parent.parent


def test_to_event_and_row_roundtrip():
    ev = to_event({"ok": False, "error": "downstream status 503", "attempts": 4, "idempotency_key": "evt-9"}, "go-relay",
                  now=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc))
    assert key_for(ev) == b"evt-9"
    row = to_row(encode(ev))
    assert row[1:] == ("go-relay", 0, 4, "evt-9", "downstream status 503")
    assert row[0].year == 2026


class FakeProducer:
    def __init__(self):
        self.sent = []

    def produce(self, topic, key, value):
        self.sent.append((topic, key, value))

    def flush(self, timeout):
        return 0


def test_publish_skips_bad_lines(tmp_path):
    log = tmp_path / "runs.jsonl"
    log.write_text('{"ok":true,"echo":"a","idempotency_key":"k1"}\nnot json\n[1]\nnull\n{"ok":false,"error":"x"}\n')
    p = FakeProducer()
    assert publish(str(log), "go-relay", p) == 2
    assert [k for _, k, _ in p.sent] == [b"k1", b"go-relay"]


def test_publish_reports_undelivered_events(tmp_path):
    log = tmp_path / "runs.jsonl"
    log.write_text('{"ok":true}\n')
    p = FakeProducer()
    p.flush = lambda timeout: 1
    with pytest.raises(RuntimeError, match="1 of 1"):
        publish(str(log), "go-relay", p)


def test_attempts_fit_the_uint8_column():
    assert [to_event({"attempts": a}, "s")["attempts"] for a in (None, 0, 3, 999, "x")] == [1, 1, 3, 255, 1]


class Msg:
    def __init__(self, v, err=None):
        self.v, self.err = v, err

    def value(self):
        return self.v

    def error(self):
        return self.err


class FakeConsumer:
    def __init__(self, batches):
        self.batches, self.commits = list(batches), 0

    def consume(self, num_messages, timeout):
        return self.batches.pop(0) if self.batches else []

    def commit(self, asynchronous):
        self.commits += 1


def good(i):
    return Msg(encode(to_event({"ok": True, "idempotency_key": f"k{i}"}, "s")))


def test_drain_batches_and_commits_after_insert():
    inserted = []
    c = FakeConsumer([[good(1), good(2), Msg(b"poison")], [good(3)]])
    assert drain(c, inserted.extend, max_batches=3) == 3
    assert c.commits == 2 and len(inserted) == 3


def test_drain_moves_past_a_batch_of_only_poison():
    c = FakeConsumer([[Msg(b"[1]"), Msg(None), Msg(b'{"ts": 5}')], [Msg(None, err="broker down")]])
    assert drain(c, lambda rows: pytest.fail("nothing to insert"), max_batches=2) == 0
    assert c.commits == 1  # the poison batch, not the consumer error


def test_drain_does_not_commit_when_insert_fails():
    c = FakeConsumer([[good(1)]])

    def boom(rows):
        raise RuntimeError("clickhouse down")

    with pytest.raises(RuntimeError):
        drain(c, boom, max_batches=1)
    assert c.commits == 0


def test_clickhouse_schema_and_rollup_in_chdb():
    chdb = pytest.importorskip("chdb")
    from chdb import session

    s = session.Session()
    db = "lab_" + uuid.uuid4().hex[:8]
    s.query(f"CREATE DATABASE {db}")
    s.query(f"USE {db}")
    for stmt in (HERE / "clickhouse" / "schema.sql").read_text().split(";"):
        body = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            s.query(body)
    s.query("INSERT INTO relay_events VALUES "
            "('2026-12-14 12:00:05', 'go-relay', 1, 1, 'k1', ''),"
            "('2026-12-14 12:00:30', 'go-relay', 0, 4, 'k2', 'downstream status 503'),"
            "('2026-12-14 12:01:10', 'go-relay', 1, 2, 'k3', ''),"
            "('2026-12-14 12:00:40', 'java-relay', 1, 1, 'k4', '')")
    out = s.query("SELECT source, toString(minute), sum(events), sum(failed), sum(retried) FROM relay_events_per_minute "
                  "GROUP BY source, minute ORDER BY source, minute", "CSV").data().strip().splitlines()
    assert out == ['"go-relay","2026-12-14 12:00:00",2,1,1', '"go-relay","2026-12-14 12:01:00",1,0,1',
                   '"java-relay","2026-12-14 12:00:00",1,0,0']
