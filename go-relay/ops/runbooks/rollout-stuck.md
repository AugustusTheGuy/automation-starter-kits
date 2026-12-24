# A release does not become ready

**Alerts:** RelayRolloutStuck

## Look

The old version is still serving, because a new pod must be ready before an old one stops. There is time to look.

1. `kubectl -n relay get pods`: the newest pod is the broken one.
2. `kubectl -n relay describe pod <pod>`, then `kubectl -n relay logs <pod>`
3. No new pod at all? `kubectl -n relay describe rs`: a quota or the security policy may refuse it.
4. Did the migration fail? `kubectl -n relay logs job/demo-go-relay-migrate`

## Act

`helm -n relay rollback demo --wait`. Releases installed with `--rollback-on-failure` do this by themselves.

## Done when

`helm -n relay status demo` says `deployed`, and all pods have the same image.
