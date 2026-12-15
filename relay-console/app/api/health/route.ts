import { NextResponse } from "next/server";
import { killSwitchOn } from "@/lib/events";

export const dynamic = "force-dynamic";

export async function GET() {
  const killed = await killSwitchOn();
  return NextResponse.json({ ok: !killed }, { status: killed ? 503 : 200 });
}
