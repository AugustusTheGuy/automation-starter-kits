"""
Add or remove the indexes in indexes.sql on a live table, without blocking writes for the build.

  python migrate.py up   --dsn postgresql://...    # safe to rerun after an interruption
  python migrate.py down --dsn postgresql://...    # rollback

Postgres cannot run CREATE INDEX CONCURRENTLY on a partitioned table, so `up` does what the manual
recommends: create an empty (invalid) index on the parent only, build each partition's index
concurrently, then attach them. The parent index becomes valid when the last partition is attached.
Steps that need a stronger lock give up after LOCK_TIMEOUT and retry, so they never queue behind a
long transaction and stall every writer behind them.
"""
from __future__ import annotations

import argparse
import time

import psycopg
from psycopg import sql

LOCK_TIMEOUT = "500ms"
TABLE = "relay_events"
INDEXES = {  # name: definition after ON <table>; the same three as indexes.sql
    "relay_events_failed_by_source": "(source, received_at DESC) WHERE status = 'failed'",
    "relay_events_idem_key": "(idempotency_key)",
    "relay_events_source_time": "(source, received_at)",
}


def with_retry(conn, statement, attempts: int = 20):
    """Run a statement that needs a brief strong lock; back off instead of queueing."""
    conn.execute(f"SET lock_timeout = '{LOCK_TIMEOUT}'")
    try:
        for i in range(attempts):
            try:
                return conn.execute(statement)
            except psycopg.errors.LockNotAvailable:
                if i == attempts - 1:
                    raise
                time.sleep(min(0.1 * 2**i, 5))
    finally:
        conn.execute("RESET lock_timeout")


def valid(conn, index: str) -> bool | None:
    """True or False for an existing index, None if it does not exist."""
    row = conn.execute("SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass(%s)", (index,)).fetchone()
    return row[0] if row else None


def partitions(conn) -> list[str]:
    rows = conn.execute("SELECT inhrelid::regclass::text FROM pg_inherits WHERE inhparent = %s::regclass ORDER BY 1", (TABLE,))
    return [r[0] for r in rows]


def up(conn) -> None:
    for name, definition in INDEXES.items():
        if valid(conn, name):
            continue
        if valid(conn, name) is None:
            with_retry(conn, sql.SQL("CREATE INDEX {} ON ONLY {} " + definition).format(sql.Identifier(name), sql.Identifier(TABLE)))
        for part in partitions(conn):
            child = f"{part}_{name.removeprefix(TABLE + '_')}"
            if valid(conn, child) is False:  # left behind by an interrupted concurrent build
                conn.execute(sql.SQL("DROP INDEX CONCURRENTLY {}").format(sql.Identifier(child)))
            conn.execute(sql.SQL("CREATE INDEX CONCURRENTLY IF NOT EXISTS {} ON {} " + definition).format(sql.Identifier(child), sql.Identifier(part)))
            with_retry(conn, sql.SQL("ALTER INDEX {} ATTACH PARTITION {}").format(sql.Identifier(name), sql.Identifier(child)))
        if not valid(conn, name):
            raise RuntimeError(f"{name} is still invalid after attaching every partition")
    conn.execute(f"ANALYZE {TABLE}")


def down(conn) -> None:
    """Dropping the parent index drops the attached ones. No table data is touched."""
    for name in reversed(INDEXES):
        with_retry(conn, sql.SQL("DROP INDEX IF EXISTS {}").format(sql.Identifier(name)))
        for part in partitions(conn):  # built but not yet attached when an `up` was interrupted
            child = f"{part}_{name.removeprefix(TABLE + '_')}"
            conn.execute(sql.SQL("DROP INDEX CONCURRENTLY IF EXISTS {}").format(sql.Identifier(child)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("direction", choices=["up", "down"])
    ap.add_argument("--dsn", required=True)
    a = ap.parse_args()
    with psycopg.connect(a.dsn, autocommit=True) as c:  # CONCURRENTLY cannot run in a transaction
        (up if a.direction == "up" else down)(c)
