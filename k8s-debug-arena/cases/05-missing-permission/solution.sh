#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch role watcher --type=json -p '[{"op": "replace", "path": "/rules/0/apiGroups", "value": [""]}]'
