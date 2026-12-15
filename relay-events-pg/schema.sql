-- Relay event store: monthly range partitions on received_at.
DROP TABLE IF EXISTS relay_events CASCADE;

CREATE TABLE relay_events (
    id              bigint GENERATED ALWAYS AS IDENTITY,
    received_at     timestamptz NOT NULL,
    source          text        NOT NULL,
    status          text        NOT NULL CHECK (status IN ('ok', 'failed')),
    idempotency_key text,
    attempts        smallint    NOT NULL DEFAULT 1,
    payload         jsonb       NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (id, received_at)
) PARTITION BY RANGE (received_at);

-- One partition per month for 2026 plus a default partition.
DO $$
DECLARE m date := date '2026-01-01';
BEGIN
  WHILE m < date '2027-01-01' LOOP
    EXECUTE format('CREATE TABLE relay_events_%s PARTITION OF relay_events FOR VALUES FROM (%L) TO (%L)',
                   to_char(m, 'YYYY_MM'), m, m + interval '1 month');
    m := m + interval '1 month';
  END LOOP;
END $$;
CREATE TABLE relay_events_default PARTITION OF relay_events DEFAULT;
