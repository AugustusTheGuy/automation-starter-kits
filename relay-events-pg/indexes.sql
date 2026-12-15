-- Indexes added after the "before" measurement. Each one targets a query in queries.sql.
-- Q1 recent failures for a source: partial index, only failed rows are indexed.
CREATE INDEX relay_events_failed_by_source ON relay_events (source, received_at DESC) WHERE status = 'failed';
-- Q2 idempotency lookup.
CREATE INDEX relay_events_idem_key ON relay_events (idempotency_key);
-- Q3 hourly counts for one source in a time window.
CREATE INDEX relay_events_source_time ON relay_events (source, received_at);
ANALYZE relay_events;
