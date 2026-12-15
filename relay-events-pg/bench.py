"""
Postgres benchmark for the relay event store.

  python bench.py --dsn postgresql://bench@127.0.0.1:55432/bench --rows 10000000 --out results.json

Steps: create the partitioned schema, load synthetic rows, run each query in queries.sql with
EXPLAIN (ANALYZE, BUFFERS) several times without secondary indexes, add indexes.sql, run again.
Records server-reported execution time (median of runs after one warm-up), the top plan node,
and whether partition pruning or an index was used.
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import statistics
import time
from pathlib import Path

import psycopg

HERE = Path(__file__).resolve().parent


def statements(sql: str) -> list[str]:
    return [s.strip() for s in sql.split(";") if s.strip() and not all(l.strip().startswith("--") for l in s.strip().splitlines())]


def load_queries() -> dict[str, str]:
    out, name = {}, None
    for block in (HERE / "queries.sql").read_text().split("-- name: ")[1:]:
        name, _, body = block.partition("\n")
        out[name.strip()] = body.strip().rstrip(";")
    return out


def run_script(conn, path: Path, rows: int | None = None):
    sql = path.read_text()
    if rows is not None:
        sql = sql.replace(":rows", str(int(rows)))
    if path.name == "schema.sql":
        conn.execute(sql)
    else:
        for s in statements(sql):
            conn.execute(s)


def nodes(plan: dict):
    yield plan
    for p in plan.get("Plans", []):
        yield from nodes(p)


def explain(conn, q: str, runs: int) -> dict:
    times, plan = [], None
    for i in range(runs + 1):
        row = conn.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + q).fetchone()[0][0]
        if i:  # first run is a warm-up
            times.append(row["Execution Time"])
        plan = row
    all_nodes = list(nodes(plan["Plan"]))
    scans = sorted({n["Node Type"] for n in all_nodes if "Scan" in n["Node Type"]})
    rels = {n.get("Relation Name") for n in all_nodes if n.get("Relation Name")}
    idx = sorted({n["Index Name"] for n in all_nodes if n.get("Index Name")})
    shared_hit = plan["Plan"].get("Shared Hit Blocks", 0)
    shared_read = plan["Plan"].get("Shared Read Blocks", 0)
    return {"median_ms": round(statistics.median(times), 3), "min_ms": round(min(times), 3), "max_ms": round(max(times), 3),
            "runs": runs, "top_node": plan["Plan"]["Node Type"], "scan_types": scans, "indexes": idx,
            "partitions_scanned": len(rels), "buffers_hit": shared_hit, "buffers_read": shared_read}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", required=True)
    ap.add_argument("--rows", type=int, default=1_000_000)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--out", default="results.json")
    a = ap.parse_args(argv)
    res = {"rows": a.rows, "runs": a.runs, "machine": platform.machine(), "queries": {}}
    with psycopg.connect(a.dsn, autocommit=True) as conn:
        res["server_version"] = conn.execute("SHOW server_version").fetchone()[0]
        run_script(conn, HERE / "schema.sql")
        t = time.perf_counter()
        run_script(conn, HERE / "load.sql", rows=a.rows)
        res["load_seconds"] = round(time.perf_counter() - t, 1)
        res["table_size"] = conn.execute("SELECT pg_size_pretty(sum(pg_total_relation_size(inhrelid))) FROM pg_inherits WHERE inhparent = 'relay_events'::regclass").fetchone()[0]
        qs = load_queries()
        for name, q in qs.items():
            res["queries"][name] = {"before": explain(conn, q, a.runs)}
        t = time.perf_counter()
        run_script(conn, HERE / "indexes.sql")
        res["index_build_seconds"] = round(time.perf_counter() - t, 1)
        res["table_size_with_indexes"] = conn.execute("SELECT pg_size_pretty(sum(pg_total_relation_size(inhrelid))) FROM pg_inherits WHERE inhparent = 'relay_events'::regclass").fetchone()[0]
        for name, q in qs.items():
            after = explain(conn, q, a.runs)
            before = res["queries"][name]["before"]
            res["queries"][name]["after"] = after
            res["queries"][name]["speedup"] = round(before["median_ms"] / after["median_ms"], 1) if after["median_ms"] else None
    Path(a.out).write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
