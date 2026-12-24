# 1. Keep idempotency keys in PostgreSQL, as leases

**Problem.** With keys in each pod's memory, a retry that lands on another pod is processed twice. The service could not run more than one copy.

**Options**
- **Redis with `SET NX PX`:** fast. But the lock runs out while slow work is still going on, or stays after a crash. It is also one more system to run and back up.
- **A PostgreSQL row lock held during the work:** simple, but it holds one database connection for as long as the slowest downstream call.
- **A PostgreSQL lease:** a row with an owner and an expiry that the owner keeps renewing. No connection is held during the work.

**Decision.** The lease: 10 seconds, renewed every 3.3 seconds. If a pod dies, the next retry takes the key over within 10 seconds.

**Price**
- Two short statements per event.
- **A crash can still cause a second delivery.** If a pod dies after the receiver got the event, but before the relay saved that, the retry delivers it again. This happened to 11 of 6,000 events in [incident 1](../incidents/001-large-requests.md), when every pod was killed over and over. The same can happen if a pod freezes for longer than its lease.

The relay therefore promises that no accepted event is lost, and that retries are not delivered twice *unless a pod dies at that moment*. Only the receiver can close the last gap. The relay passes the key on in `Idempotency-Key`, so the receiver can recognize a repeat.
