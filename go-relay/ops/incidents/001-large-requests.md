# Incident 1: large unsigned requests took the relay down

Found on purpose, by the `large-bodies` drill on 2026-12-23, in the local lab. Data: [before](001-before-the-fix.json), [after](../results/large-bodies.json).

## Impact

For 32 seconds, 4,823 of 11,423 requests failed. All three pods were down at the same time for part of it. Senders retried, so no event was lost, but **11 of 6,000 events were delivered twice**.

## Timeline (seconds after the fault)

| | |
|---|---|
| 0 | A client without the signing key opens 100 connections, each sending 1 MB requests |
| 1 | First failed requests. Pods are killed for memory |
| 10 | `RelayOutOfMemory` fires |
| 16 to 31 | Second wave: restarted pods are killed again. 8 restarts in total |
| 32 | The flood ends, and the last request fails |
| 40 | `RelayBelowMinimumReplicas` fires |
| 42 | Three pods ready again, without help |

## Cause

A signature covers the body, so the relay reads the whole body before it can reject the sender. Nothing limited how much memory all bodies together could take. A 1 MB body needed up to three times that while its buffer grew, and a pod has 64 MiB.

The flood needed no key. Every one of its requests would have ended in a 401.

**Why were events delivered twice?** A pod was killed after the receiver had the event, but before the relay had saved that. The claim ran out, and the retry delivered the event again. This gap exists in every relay whose receiver cannot take part in the bookkeeping ([decision 1](../decisions/001-idempotency-in-postgresql.md)).

## Fix

- A 12 MiB budget for bodies per pod. A request reserves its size before it is read. Large ones above the budget get 429 at once ([decision 4](../decisions/004-cap-memory-for-request-bodies.md)).
- One allocation of the right size, instead of a growing buffer.
- `GOMEMLIMIT` below the container's limit, so the garbage collector works harder before the kernel steps in.
- A test that holds large bodies open and checks that normal events still pass, and a new alert, `RelayRefusingLargeRequests`.

| Same drill | Before | After |
|---|---|---|
| Failed requests from signed senders | 4,823 | 0 |
| Pod restarts | 8 | 0 |
| Fewest ready pods | 0 | 3 |
| Events delivered twice | 11 | 0 |
| p99 response time | 453 ms | 55 ms |

The response time during a flood varies: an earlier run after the fix had a p99 of 784 ms, also without a failed request. The flood still keeps the CPU busy, and autoscaling went from 3 to 8 pods.

## What I would still do in production

Limit body size and request rate per sender at the load balancer. The budget keeps the relay alive, but it does not make the flood free.
