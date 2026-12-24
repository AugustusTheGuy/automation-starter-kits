# Senders are getting errors

**Alerts:** RelayErrorBudgetFastBurn, RelayErrorBudgetSlowBurn

## Look

1. Which answers? In Grafana, open *Requests per second by status*. Or:
   `sum by (code) (rate(relay_request_duration_seconds_count{code=~"5.."}[5m]))`
2. **502:** the relay works, the receiver does not. Check `relay_forward_failures_total` and the receiver itself.
3. **503 "store unavailable":** go to [store-unavailable](store-unavailable.md).
4. **503 "overloaded":** go to [out-of-memory](out-of-memory.md).
5. Did it start with a release? `helm -n relay history demo`

## Act

- After a release: `helm -n relay rollback demo --wait`. Look for the cause afterwards.
- Receiver down: nothing to do here. The relay retries, and senders get 502 and retry with the same key. Tell the receiver's owner.

## Done when

The 5-minute error rate returns to zero. The page ends within about 5 minutes.
