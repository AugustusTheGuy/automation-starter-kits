**Look:** `kubectl get events` shows `Evicted` with `Usage of EmptyDir volume "data" exceeds the limit "20Mi"`. In a fresh pod, `ls -l /data` shows the file growing by about 1 MB a second.

**Cause:** the log is never rotated. Any limit is reached sooner or later.

**Fix:** turn on rotation at a size well under the volume's limit, and keep the limit: it protects the other pods on the node.

**Prevent:** write logs to standard output where possible. Alert on growth rate, not only on how full the disk is.
