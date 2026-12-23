"""Online migration tests against DATABASE_URL (skipped if unset)."""
import os
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bench  # noqa: E402
import migrate  # noqa: E402
import psycopg  # noqa: E402

DSN = os.getenv("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="DATABASE_URL not set")


@pytest.fixture
def conn():
    with psycopg.connect(DSN, autocommit=True) as c:
        bench.run_script(c, bench.HERE / "schema.sql")
        bench.run_script(c, bench.HERE / "load.sql", rows=20_000)
        yield c


def index_defs(c):
    """Definitions on the parent table, without names, as Postgres prints them."""
    rows = c.execute("SELECT indexdef FROM pg_indexes WHERE tablename = 'relay_events' AND indexname NOT LIKE '%pkey'")
    return sorted(r[0].split(" ON ", 1)[1].removeprefix("ONLY ") for r in rows)


def leftovers(c):
    return c.execute("SELECT count(*) FROM pg_indexes WHERE tablename LIKE 'relay_events%' AND indexname NOT LIKE '%pkey'").fetchone()[0]


def test_up_matches_indexes_sql_and_down_removes_everything(conn):
    rows = conn.execute("SELECT count(*) FROM relay_events").fetchone()
    migrate.up(conn)
    online = index_defs(conn)
    assert len(online) == 3 and all(migrate.valid(conn, i) for i in migrate.INDEXES)
    migrate.up(conn)  # rerun is a no-op
    migrate.down(conn)
    assert leftovers(conn) == 0
    bench.run_script(conn, bench.HERE / "indexes.sql")
    assert index_defs(conn) == online
    assert conn.execute("SELECT count(*) FROM relay_events").fetchone() == rows


def test_resumes_after_an_interrupted_build(conn):
    # Duplicate keys make a concurrent unique build fail and leave an invalid index behind.
    conn.execute("INSERT INTO relay_events (received_at, source, status, idempotency_key) SELECT '2026-03-05', 's', 'ok', 'dup' FROM generate_series(1, 2)")
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute("CREATE UNIQUE INDEX CONCURRENTLY relay_events_2026_03_idem_key ON relay_events_2026_03 (idempotency_key)")
    assert migrate.valid(conn, "relay_events_2026_03_idem_key") is False
    migrate.up(conn)
    assert all(migrate.valid(conn, i) for i in migrate.INDEXES)


def test_waits_for_a_blocker_without_queueing(conn):
    """A transaction holding a conflicting lock delays the migration, but it finishes afterwards."""
    done = threading.Event()

    def run():
        with psycopg.connect(DSN, autocommit=True) as c:
            migrate.up(c)
        done.set()

    with psycopg.connect(DSN) as blocker:
        blocker.execute("INSERT INTO relay_events (received_at, source, status) VALUES ('2026-01-02', 's', 'ok')")
        th = threading.Thread(target=run)
        th.start()
        time.sleep(1.2)
        assert not done.is_set()
        # Other writers still get through while the migration is backing off.
        with psycopg.connect(DSN, autocommit=True) as other:
            t = time.perf_counter()
            other.execute("INSERT INTO relay_events (received_at, source, status) VALUES ('2026-01-03', 's', 'ok')")
            assert time.perf_counter() - t < 1
        blocker.commit()
    th.join(timeout=60)
    assert done.is_set() and all(migrate.valid(conn, i) for i in migrate.INDEXES)
