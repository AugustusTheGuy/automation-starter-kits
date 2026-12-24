**Look:** `kubectl get endpointslices -l kubernetes.io/service-name=shop` is empty, so the Service matches no pod. `kubectl get pods --show-labels` shows `role=web`, not `role=frontend`. After fixing that, connections are refused: the pods listen on 8080, not 80.

**Cause:** two faults, a wrong label in the selector and a wrong target port. The second is invisible until the first is fixed.

**Fix:** select `role: web`, and refer to the port by its name so a later change of number cannot break it.

**Prevent:** test through the Service, not against a pod. Alert when a Service has no endpoints.
