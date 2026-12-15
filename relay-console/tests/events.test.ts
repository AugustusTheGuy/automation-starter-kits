import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import path from "node:path";
import { filterEvents, parseLog, summarize } from "@/lib/events";

const fixture = readFileSync(path.join(__dirname, "..", "fixtures", "runs.jsonl"), "utf8");

describe("parseLog", () => {
  it("parses rows and counts bad lines", () => {
    const { events, unparseable } = parseLog(fixture);
    expect(events).toHaveLength(5);
    expect(unparseable).toBe(1);
    expect(summarize(events, unparseable)).toEqual({ total: 5, ok: 4, failed: 1, unparseable: 1, retried: 2 });
  });
  it("rejects non-object JSON", () => {
    expect(parseLog("[1]\n42\nnull").unparseable).toBe(3);
  });
});

describe("filterEvents", () => {
  const { events } = parseLog(fixture);
  it("filters by status and text", () => {
    expect(filterEvents(events, "failed", "")).toHaveLength(1);
    expect(filterEvents(events, "ok", "order")).toHaveLength(2);
    expect(filterEvents(events, "all", "EVT-1002")).toHaveLength(1);
  });
});
