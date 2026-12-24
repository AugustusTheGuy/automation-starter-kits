**Look:** `kubectl describe pod` shows `Liveness probe failed: connection refused`, then `Killing`. The logs end at `loading index`, and the exit code is 137 with no out-of-memory note.

**Cause:** the liveness probe gives up after about 14 seconds, but the program needs 20 to start. Kubernetes kills it before it can answer, every time.

**Fix:** add a startup probe. Liveness checks begin only after it succeeds, so the start may be slow while a later hang is still caught within seconds.

**Prevent:** never stretch the liveness probe to cover a slow start. That trades a visible failure for a hidden one.
