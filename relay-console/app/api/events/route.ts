import { NextResponse } from "next/server";
import { killSwitchOn, loadEvents } from "@/lib/events";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const limit = Math.min(Math.max(Number(new URL(req.url).searchParams.get("limit") ?? 50) || 50, 1), 500);
  const { events, summary } = await loadEvents(limit);
  return NextResponse.json({ killed: await killSwitchOn(), summary, events });
}
