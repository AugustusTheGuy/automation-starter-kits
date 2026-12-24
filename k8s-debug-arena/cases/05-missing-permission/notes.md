**Look:** the pod logs `HTTP 403`. `kubectl auth can-i list configmaps --as=system:serviceaccount:<ns>:watcher` says no, although a Role that names `configmaps` is bound to the account.

**Cause:** the Role puts ConfigMaps in the `apps` API group. They belong to the core group, which is written as an empty string. Kubernetes accepts the Role without a warning, because the group and resource names are not checked against each other.

**Fix:** `apiGroups: [""]`.

**Prevent:** test permissions with `kubectl auth can-i` in CI, for what should work and for what should not.
