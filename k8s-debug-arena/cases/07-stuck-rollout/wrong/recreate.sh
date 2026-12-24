#!/bin/sh
# expect: every pod at once
set -e
# Gets version 2 out by stopping every pod first.
kubectl -n "$NS" patch deployment gateway --type=json -p '[{"op": "replace", "path": "/spec/strategy", "value": {"type": "Recreate"}}]'
