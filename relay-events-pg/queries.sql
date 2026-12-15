-- name: q1_recent_failures
SELECT id, received_at, attempts FROM relay_events
WHERE source = 'src-042' AND status = 'failed'
ORDER BY received_at DESC LIMIT 50;

-- name: q2_idempotency_lookup
SELECT id, status FROM relay_events WHERE idempotency_key = 'evt-4242424';

-- name: q3_hourly_counts_one_day
SELECT date_trunc('hour', received_at) AS hour, count(*) AS n, count(*) FILTER (WHERE status = 'failed') AS failed
FROM relay_events
WHERE source = 'src-007' AND received_at >= '2026-07-01' AND received_at < '2026-07-02'
GROUP BY 1 ORDER BY 1;
