# Pods are killed for memory, or large requests are refused

**Alerts:** RelayOutOfMemory, RelayRefusingLargeRequests

## Look

1. Restarts: `kubectl -n relay get pods`. The reason: `kubectl -n relay describe pod <pod>` shows `OOMKilled`.
2. Is someone sending many large requests? `rate(relay_shed_total[1m])`, and 401 answers in *Requests per second by status*.
3. If nothing is refused and memory still climbs, it is a leak or a limit that is too low. Watch `kubectl -n relay top pods` against the limit.

## Act

- Refusals are the protection doing its job. Block the sender at the load balancer if it goes on.
- The three settings belong together: `MAX_INFLIGHT_BYTES` (12 MiB) < `goMemLimit` (48 MiB) < `resources.limits.memory` (64 MiB). Raise all three, never just one.

## Done when

No restarts for 15 minutes.
