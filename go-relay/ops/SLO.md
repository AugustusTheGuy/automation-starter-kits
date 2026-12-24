# Service level objectives

The relay accepts signed webhooks and passes each one on once. Senders care about three things: is my event accepted, how fast, and does it arrive exactly once.

| Objective | Measured as | Target, 30 days | Error budget |
|---|---|---|---|
| Availability | POST requests not answered with 5xx, from `relay_request_duration_seconds_count` | 99.9% | 43 minutes of full outage |
| Latency | Successful POST requests answered within 100 ms, downstream call included | 99% | 1 in 100 requests |
| Correctness | Events lost, although the sender retried. Events delivered twice, although no pod crashed | 0 | none |

These targets are choices made for this lab, not promises to a customer. Correctness cannot be read from the relay's own metrics, because a relay that loses an event does not know it. The [failure drills](results/README.md) measure it from outside: the load generator numbers every event, and the receiving end counts what arrives. A crash can cause a second delivery ([why](decisions/001-idempotency-in-postgresql.md)).

**What does not count against availability:** 4xx answers. 401 is a wrong signature, and 429 is a sender with too many large requests. Requests that never reach a pod are missing from these metrics too, which is why the drills count failures at the sender.

## Alerts

`page` alerts fire on what senders notice. `ticket` alerts point at causes, and can wait until morning.

| Burn rate | Windows | Budget used when it fires | Severity |
|---|---|---|---|
| 14.4 | 5 minutes and 1 hour | 2% | page |
| 6 | 30 minutes and 6 hours | 5% | ticket |

Both windows must agree. The long one ignores a blip, and the short one ends the alert soon after the problem ends. `monitoring/rules_test.yml` tests both directions: which alerts fire, and which stay quiet.

## When the budget runs out

Stop feature releases, and work only on what used it up, until the 30-day figure is back above the target.
