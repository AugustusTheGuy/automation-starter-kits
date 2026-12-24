"""
What the indexes cost writers: during the build (plain vs migrate.py) and afterwards.

  python write_impact.py --dsn postgresql://... --rows 10000000 --out write-impact-10m.json

One client inserts single rows in a loop while the indexes are built, and its slowest insert is
recorded. Then batches of 100,000 rows are inserted and rolled back, without and with the indexes.
"""
from __future__ import annotations

import argparse
import json
import statistics
import threading
import time
from pathlib import Path

import psycopg

import bench
import migrate

INSERT = "INSERT INTO relay_events (received_at, source, status, idempotency_key) VALUES ('2026-07-01', 'src-007', 'ok', 'live-' || %s)"
BATCH = """INSERT INTO relay_events (received_at, source, status, idempotency_key)
SELECT timestamptz '2026-01-01' + random() * interval '364 days', 'src-' || lpad((g %% 200)::text, 3, '0'),
       CASE WHEN g %% 50 = 0 THEN 'failed' ELSE 'ok' END, 'batch-' || g FROM generate_series(1, %s) g"""


def build_under_load(dsn: str, build) -> dict:
    stop, latencies = threading.Event(), []

    def writer():
        with psycopg.connect(dsn, autocommit=True) as c:
            n = 0
            while not stop.is_set():
                t = time.perf_counter()
                c.execute(INSERT, (n,))
                latencies.append(time.perf_counter() - t)
                n += 1

    th = threading.Thread(target=writer)
    th.start()
    try:
        time.sleep(0.5)
        latencies.clear()
        t = time.perf_counter()
        with psycopg.connect(dsn, autocommit=True) as c:
            build(c)
        seconds = time.perf_counter() - t
    finally:
        stop.set()
        th.join()
    return {"build_seconds": round(seconds, 1), "slowest_insert_ms": round(max(latencies) * 1000, 1),
            "median_insert_ms": round(statistics.median(latencies) * 1000, 3), "inserts_during_build": len(latencies)}


def batch_seconds(dsn: str, size: int, runs: int) -> float:
    times = []
    with psycopg.connect(dsn) as c:
        for i in range(runs + 1):
            t = time.perf_counter()
            c.execute(BATCH, (size,))
            if i:  # first run is a warm-up
                times.append(time.perf_counter() - t)
            c.rollback()
    return statistics.median(times)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", required=True)
    ap.add_argument("--rows", type=int, default=1_000_000)
    ap.add_argument("--batch", type=int, default=100_000)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--out", default="write-impact.json")
    a = ap.parse_args(argv)
    with psycopg.connect(a.dsn, autocommit=True) as c:
        bench.run_script(c, bench.HERE / "schema.sql")
        bench.run_script(c, bench.HERE / "load.sql", rows=a.rows)
        c.execute("VACUUM ANALYZE relay_events")
        res = {"rows": a.rows, "batch": a.batch, "runs": a.runs, "server_version": c.execute("SHOW server_version").fetchone()[0]}
        without = batch_seconds(a.dsn, a.batch, a.runs)
        res["plain_build"] = build_under_load(a.dsn, lambda k: bench.run_script(k, bench.HERE / "indexes.sql"))
        migrate.down(c)
        res["online_build"] = build_under_load(a.dsn, migrate.up)
        with_idx = batch_seconds(a.dsn, a.batch, a.runs)
    res["batch_insert"] = {"rows_per_s_without_indexes": round(a.batch / without), "rows_per_s_with_indexes": round(a.batch / with_idx),
                           "slowdown": round(with_idx / without, 2)}
    Path(a.out).write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
