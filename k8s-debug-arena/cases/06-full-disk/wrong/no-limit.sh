#!/bin/sh
# expect: no limit
set -e
# Now it fills the node's disk and takes its neighbours down too.
kubectl -n "$NS" patch deployment audit --type=json -p '[{"op": "remove", "path": "/spec/template/spec/volumes/0/emptyDir/sizeLimit"}]'
