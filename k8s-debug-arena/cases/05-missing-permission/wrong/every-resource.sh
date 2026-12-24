#!/bin/sh
# expect: too much access
set -e
kubectl -n "$NS" patch role watcher --type=json -p '[{"op": "replace", "path": "/rules/0", "value": {"apiGroups": [""], "resources": ["*"], "verbs": ["get", "list", "watch"]}}]'
