# The database cannot be reached

**Alerts:** RelayStoreUnavailable

## Look

Events with an `Idempotency-Key` get 503 with `Retry-After`. That is on purpose. Without the database the relay cannot know whether another pod already handled the event, and a late event is better than a double one. Events without a key still pass.

1. Lab: `kubectl -n ops get pod postgres-0`. AWS: `aws rds describe-events --source-type db-instance --duration 60`
2. Refused, timed out, or wrong password? `kubectl -n relay logs deploy/demo-go-relay | grep store`
3. **Too many connections:** `SELECT count(*) FROM pg_stat_activity;` against `SHOW max_connections;`
4. **Wrong password after a rotation:** the relay reads the password file for every new connection. Check that the file in the pod is new.

## Act

- Do **not** restart the relay. It reconnects by itself, and restarting removes capacity you still have.
- Do **not** remove `DATABASE_URL` to "get going again". That allows double processing.

## Done when

`relay_store_errors_total` stops rising. Senders retry, so no events are missing.
