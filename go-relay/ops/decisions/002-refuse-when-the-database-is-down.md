# 2. Refuse events when the database is down, and stay ready

**Problem.** Without the database, the relay cannot tell a new event from a repeated one.

**Decision**
- Events with a key get 503 with `Retry-After`. The sender keeps the event and tries again. A late event can be repaired, and a payment made twice often cannot.
- Events without a key asked for no protection, so they still pass.
- `/readyz` does **not** check the database. If it did, one database blip would take every pod out of the Service at the same moment. Senders would then get connection errors instead of a clear 503, and events without a key would fail too.
- `/livez` does not check it either. Restarting pods does not repair a database.

**Price.** The relay is only as available as its database. The `database-outage` drill shows what that costs. In production this is the argument for a standby database (`production = true` in `cloud-deploy/aws-eks`).
