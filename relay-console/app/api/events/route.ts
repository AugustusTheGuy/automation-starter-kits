import { NextResponse } from "next/server";
import { killSwitchOn, loadEvents, summarize } from "@/lib/events";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const limit = Math.min(Math.max(Number(new URL(req.url).searchParams.get("limit") ?? 50) || 50, 1), 500);
  const { events, unparseable } = await loadEvents(limit);
  return NextResponse.json({ killed: await killSwitchOn(), summary: summarize(events, unparseable), events });
}
