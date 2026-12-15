import { EventTable } from "@/components/EventTable";
import { killSwitchOn, loadEvents, summarize } from "@/lib/events";

export const dynamic = "force-dynamic";

export default async function Home() {
  const [{ events, unparseable, source, missing }, killed] = await Promise.all([loadEvents(), killSwitchOn()]);
  const s = summarize(events, unparseable);
  return (
    <main>
      <h1>Relay console</h1>
      <p>
        Status:{" "}
        <strong data-testid="status">{killed ? "KILLED (503)" : missing ? "no log yet" : "accepting"}</strong> · log{" "}
        <code>{source}</code>
      </p>
      <p>
        {s.total} events · {s.ok} ok · {s.failed} failed · {s.retried} retried · {s.unparseable} unparseable lines
      </p>
      <EventTable events={events} />
    </main>
  );
}
