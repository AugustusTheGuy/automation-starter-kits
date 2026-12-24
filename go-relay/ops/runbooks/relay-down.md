# Too few pods, or none

**Alerts:** RelayDown, RelayBelowMinimumReplicas

## Look

1. `kubectl -n relay get pods -o wide`
2. **Pending:** `kubectl -n relay describe pod <pod>`. The last events say what is missing: CPU, memory, or a node.
3. **CrashLoopBackOff:** `kubectl -n relay logs <pod> --previous`
4. **Running, but not ready:** `/readyz` fails while the KILL switch is on, or while the pod shuts down.
5. **All pods fine, but RelayDown fires:** Prometheus cannot find or reach them. Check its *Targets* page and its log for `forbidden`. This happened while building the lab: a change removed its permission to list pods, and the alert was right to fire.

## Act

- After a release: `helm -n relay rollback demo --wait`.
- A node is gone: [node-lost](node-lost.md).

## Done when

Three or more pods are ready, and Prometheus shows each as `up`.
