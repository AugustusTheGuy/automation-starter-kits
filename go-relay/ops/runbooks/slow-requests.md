# Requests are slow

**Alerts:** RelaySlow, RelayAtMaximumReplicas

## Look

1. Is it the receiver? The relay's time includes the call to `FORWARD_URL`. Compare with the receiver's own latency.
2. CPU limit reached? `kubectl -n relay top pods`, and `kubectl -n relay get hpa`.
3. Database slow? `SELECT wait_event_type, state, count(*) FROM pg_stat_activity GROUP BY 1, 2;`
4. One pod only? `histogram_quantile(0.95, sum by (le, pod) (rate(relay_request_duration_seconds_bucket[5m])))`. If so, delete that pod.

## Act

- At the maximum number of pods, with the CPU busy: raise `autoscaling.maxReplicas`. First check that pods x `pool_max_conns` stays under the database's `max_connections`.

## Done when

p95 under 100 ms for 10 minutes.
