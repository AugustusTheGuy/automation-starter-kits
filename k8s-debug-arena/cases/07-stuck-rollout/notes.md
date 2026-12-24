**Look:** `kubectl rollout status` waits. The new ReplicaSet has no pods, so there is no pod to describe. `kubectl describe replicaset` has the answer: `exceeded quota: team, requested: requests.cpu=100m, used: 300m, limited: 300m`.

**Cause:** `maxUnavailable: 0` means a new pod must start before an old one stops. That needs room for a fourth pod, and the quota has none.

**Fix:** replace one pod at a time, with `maxSurge: 0` and `maxUnavailable: 1`. Two pods keep serving, which is what the team asked for.

**Prevent:** a quota has to include room for a release. Alert on the `Progressing=False` condition, because a stuck rollout looks healthy from outside.
