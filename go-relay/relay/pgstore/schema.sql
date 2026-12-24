CREATE TABLE IF NOT EXISTS idempotency_keys (
    key         text PRIMARY KEY,
    owner       text        NOT NULL,          -- random token of the request that holds the key
    lease_until timestamptz NOT NULL,          -- an unfinished claim can be taken over after this
    body        bytea,                         -- response to replay, set when the request succeeds
    done_at     timestamptz
);
CREATE INDEX IF NOT EXISTS idempotency_keys_done_at ON idempotency_keys (done_at);
