-- Synthetic load: :rows rows spread across 2026, 200 sources, ~2% failures, unique idempotency keys.
-- Usage: psql -v rows=10000000 -f load.sql
INSERT INTO relay_events (received_at, source, status, idempotency_key, attempts, payload)
SELECT timestamptz '2026-01-01 00:00:00+00' + (g::double precision / :rows) * interval '365 days',
       'src-' || lpad(((g * 7919) % 200)::text, 3, '0'),
       CASE WHEN (g * 104729) % 50 = 0 THEN 'failed' ELSE 'ok' END,
       'evt-' || g,
       CASE WHEN (g * 104729) % 50 = 0 THEN 4 WHEN g % 17 = 0 THEN 2 ELSE 1 END,
       jsonb_build_object('text', 'event ' || g, 'amount', (g % 1000))
FROM generate_series(1::bigint, :rows::bigint) AS g;
ANALYZE relay_events;
