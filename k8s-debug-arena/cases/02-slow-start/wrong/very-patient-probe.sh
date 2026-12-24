#!/bin/sh
# expect: over a minute
set -e
# Also survives the start, but a hung process keeps running for ten minutes.
kubectl -n "$NS" patch deployment search --type=json -p '[{"op": "replace", "path": "/spec/template/spec/containers/0/livenessProbe/failureThreshold", "value": 200}]'
