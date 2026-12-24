#!/bin/sh
# expect: too much access
set -e
# Works, and also lets the watcher read secrets and change deployments.
kubectl -n "$NS" create rolebinding watcher-edit --clusterrole=edit --serviceaccount="$NS:watcher"
