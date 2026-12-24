**Look:** `kubectl get pdb` shows `ALLOWED DISRUPTIONS 0`, although every pod is healthy.

**Cause:** the budget demands two available pods, and there are exactly two. No pod may ever be evicted.

**Fix:** `maxUnavailable: 1`. It keeps working when the number of replicas changes, while a fixed `minAvailable` breaks again at the next scale-down.

**Prevent:** alert when a budget allows no disruption for more than a few minutes. Otherwise you find out during maintenance.
