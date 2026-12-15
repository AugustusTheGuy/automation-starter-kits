-- Raw relay events, ordered for per-source time-range scans.
CREATE TABLE IF NOT EXISTS relay_events
(
    ts              DateTime64(3, 'UTC'),
    source          LowCardinality(String),
    ok              UInt8,
    attempts        UInt8,
    idempotency_key String,
    error           String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (source, ts);

-- Per-minute rollup kept up to date by a materialized view.
CREATE TABLE IF NOT EXISTS relay_events_per_minute
(
    minute   DateTime('UTC'),
    source   LowCardinality(String),
    events   UInt64,
    failed   UInt64,
    retried  UInt64
)
ENGINE = SummingMergeTree
ORDER BY (source, minute);

CREATE MATERIALIZED VIEW IF NOT EXISTS relay_events_per_minute_mv TO relay_events_per_minute AS
SELECT toStartOfMinute(ts) AS minute, source, count() AS events,
       countIf(ok = 0) AS failed, countIf(attempts > 1) AS retried
FROM relay_events
GROUP BY minute, source;
