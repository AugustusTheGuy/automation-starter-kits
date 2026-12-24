#!/bin/sh
# expect: one pod is not enough
set -e
# Now a single pod is all there is, and it may be evicted.
kubectl -n "$NS" patch pdb payments --type=merge -p '{"spec": {"minAvailable": null, "maxUnavailable": 1}}'
kubectl -n "$NS" scale deployment payments --replicas=1
