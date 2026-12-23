import { afterEach, describe, expect, it } from "vitest";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { GET as events } from "@/app/api/events/route";
import { GET as health } from "@/app/api/health/route";

afterEach(() => {
  delete process.env.KILL_FILE;
  delete process.env.RELAY_LOG;
});

describe("route handlers", () => {
  it("returns newest events first with a summary", async () => {
    const res = await events(new Request("http://x/api/events?limit=2"));
    const body = await res.json();
    expect(body.killed).toBe(false);
    expect(body.events.map((e: { line: number }) => e.line)).toEqual([5, 4]);
    // The summary covers the whole log, not just the two events returned.
    expect(body.summary).toEqual({ total: 5, ok: 4, failed: 1, unparseable: 1, retried: 2 });
  });
  it("health turns 503 when the KILL file exists", async () => {
    expect((await health()).status).toBe(200);
    const d = mkdtempSync(path.join(tmpdir(), "kill-"));
    writeFileSync(path.join(d, "KILL"), "");
    process.env.KILL_FILE = path.join(d, "KILL");
    expect((await health()).status).toBe(503);
  });
});
