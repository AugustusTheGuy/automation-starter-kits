import { promises as fs } from "node:fs";
import path from "node:path";
import { parseLog, summarize, type RelayEvent, type Summary } from "./relay";

export * from "./relay";

export function logPath(): string {
  return process.env.RELAY_LOG ?? path.join(process.cwd(), "fixtures", "runs.jsonl");
}

export type Loaded = { events: RelayEvent[]; summary: Summary; source: string; missing: boolean };

/** Newest `limit` events first, with a summary of the whole log rather than of that window. */
export async function loadEvents(limit = 200): Promise<Loaded> {
  let text = "";
  try {
    text = await fs.readFile(/*turbopackIgnore: true*/ logPath(), "utf8");
  } catch {
    return { events: [], summary: summarize([], 0), source: logPath(), missing: true };
  }
  const { events, unparseable } = parseLog(text);
  return {
    events: events.slice(-limit).reverse(),
    summary: summarize(events, unparseable),
    source: logPath(),
    missing: false,
  };
}

export async function killSwitchOn(): Promise<boolean> {
  const p = process.env.KILL_FILE;
  if (!p) return false;
  try {
    await fs.access(/*turbopackIgnore: true*/ p);
    return true;
  } catch {
    return false;
  }
}
