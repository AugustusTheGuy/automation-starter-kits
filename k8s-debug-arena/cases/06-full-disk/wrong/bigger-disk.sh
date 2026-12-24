#!/bin/sh
# expect: grows without end|evicted again
set -e
# What was done last month. The file still grows without end.
kubectl -n "$NS" patch deployment audit --type=json -p '[{"op": "replace", "path": "/spec/template/spec/volumes/0/emptyDir/sizeLimit", "value": "2Gi"}]'
