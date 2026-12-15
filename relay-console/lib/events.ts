import { promises as fs } from "node:fs";
import path from "node:path";
import { parseLog } from "./relay";

export * from "./relay";

export function logPath(): string {
  return process.env.RELAY_LOG ?? path.join(process.cwd(), "fixtures", "runs.jsonl");
}

export async function loadEvents(limit = 200) {
  let text = "";
  try {
    text = await fs.readFile(logPath(), "utf8");
  } catch {
    return { events: [], unparseable: 0, source: logPath(), missing: true };
  }
  const { events, unparseable } = parseLog(text);
  return { events: events.slice(-limit).reverse(), unparseable, source: logPath(), missing: false };
}

export async function killSwitchOn(): Promise<boolean> {
  const p = process.env.KILL_FILE;
  if (!p) return false;
  try {
    await fs.access(p);
    return true;
  } catch {
    return false;
  }
}
