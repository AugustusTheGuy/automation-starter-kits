"use client";

import { useMemo, useState } from "react";
import { filterEvents, type Filter, type RelayEvent } from "@/lib/relay";

export function EventTable({ events }: { events: RelayEvent[] }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [q, setQ] = useState("");
  const shown = useMemo(() => filterEvents(events, filter, q), [events, filter, q]);
  return (
    <section>
      <label>
        Show{" "}
        <select aria-label="filter" value={filter} onChange={(e) => setFilter(e.target.value as Filter)}>
          <option value="all">all</option>
          <option value="ok">ok</option>
          <option value="failed">failed</option>
        </select>
      </label>{" "}
      <input aria-label="search" placeholder="search" value={q} onChange={(e) => setQ(e.target.value)} />
      <table style={{ width: "100%", marginTop: "1rem", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th align="left">Line</th>
            <th align="left">Result</th>
            <th align="left">Text / error</th>
            <th align="left">Idempotency key</th>
            <th align="left">Attempts</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((e) => (
            <tr key={e.line} data-testid="row">
              <td>{e.line}</td>
              <td>{e.ok ? "ok" : "failed"}</td>
              <td>{e.ok ? e.echo : e.error}</td>
              <td>{e.idempotency_key ?? ""}</td>
              <td>{e.attempts ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {shown.length === 0 && <p>No matching events.</p>}
    </section>
  );
}
