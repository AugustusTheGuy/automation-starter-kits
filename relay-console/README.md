# relay-console

A Next.js (App Router, TypeScript, React 19) dashboard for the webhook relay's JSON-lines log: status (accepting / KILL switch on), counts of ok, failed, retried and unparseable rows, and an event table with a status filter and text search.

Built in December 2026 as a demonstration. It has no production users and reads fixture data unless you point it at a real log.

## Layout

| Path | What it is |
|---|---|
| `app/page.tsx` | Server component: reads the log and KILL status, renders the summary. |
| `components/EventTable.tsx` | Client component: filter (all / ok / failed) and search over echo, error and idempotency key. |
| `app/api/events/route.ts` | `GET /api/events?limit=N`: newest events first, summary, KILL flag. |
| `app/api/health/route.ts` | `GET /api/health`: 200, or 503 when `KILL_FILE` exists. |
| `lib/relay.ts` / `lib/events.ts` | Pure parsing/filtering shared with the client; file access kept server-side. |
| `fixtures/runs.jsonl` | Sample rows in the format written by `go-relay/` (includes one bad line on purpose). |

## Run

```bash
cd relay-console
npm ci
npm run dev                                   # fixture data
RELAY_LOG=../go-relay/runs.jsonl KILL_FILE=../go-relay/KILL npm run dev
npm test && npm run typecheck && npm run build
```

## Measured (Linux box, Node 22, Next.js 16.5.3, 2026-12-23)

- `vitest run`: 6 tests in 3 files passed (log parsing, filtering, the table component with React Testing Library, both route handlers including the 503 KILL case).
- `tsc --noEmit`: clean. `npm audit`: 0 vulnerabilities.
- `next build`: compiled successfully; `/` and both API routes are dynamic.
- 2026-12-14, on Next.js 15: `next start` checked with curl: `/api/health` returned 200 `{"ok":true}`; `/api/events?limit=2` returned the two newest fixture rows; the page showed status "accepting".
