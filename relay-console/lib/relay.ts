// Pure helpers shared by server and client components (no Node imports).
export type RelayEvent = {
  line: number;
  ok: boolean;
  echo?: string;
  error?: string;
  idempotency_key?: string;
  forwarded?: boolean;
  attempts?: number;
};

export type Summary = { total: number; ok: number; failed: number; unparseable: number; retried: number };

/** Parse a relay JSON-lines log. Bad lines are counted, not thrown. */
export function parseLog(text: string): { events: RelayEvent[]; unparseable: number } {
  const events: RelayEvent[] = [];
  let unparseable = 0;
  text.split("\n").forEach((raw, i) => {
    const line = raw.trim();
    if (!line) return;
    try {
      const o = JSON.parse(line);
      if (o === null || typeof o !== "object" || Array.isArray(o)) throw new Error("not an object");
      events.push({
        line: i + 1,
        ok: o.ok === true,
        echo: typeof o.echo === "string" ? o.echo : undefined,
        error: typeof o.error === "string" ? o.error : undefined,
        idempotency_key: typeof o.idempotency_key === "string" ? o.idempotency_key : undefined,
        forwarded: typeof o.forwarded === "boolean" ? o.forwarded : undefined,
        attempts: typeof o.attempts === "number" ? o.attempts : undefined,
      });
    } catch {
      unparseable++;
    }
  });
  return { events, unparseable };
}

export function summarize(events: RelayEvent[], unparseable: number): Summary {
  return {
    total: events.length,
    ok: events.filter((e) => e.ok).length,
    failed: events.filter((e) => !e.ok).length,
    unparseable,
    retried: events.filter((e) => (e.attempts ?? 1) > 1).length,
  };
}

export type Filter = "all" | "ok" | "failed";

export function filterEvents(events: RelayEvent[], filter: Filter, q: string): RelayEvent[] {
  const needle = q.trim().toLowerCase();
  return events.filter((e) => {
    if (filter === "ok" && !e.ok) return false;
    if (filter === "failed" && e.ok) return false;
    if (!needle) return true;
    return [e.echo, e.error, e.idempotency_key].some((s) => s?.toLowerCase().includes(needle));
  });
}

