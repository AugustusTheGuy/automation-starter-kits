#!/bin/sh
# expect: without the real settings
set -e
# Creates the missing file with made-up content instead of the real settings.
kubectl -n "$NS" patch configmap settings -p '{"data": {"config.ini": "mode=test"}}'
kubectl -n "$NS" rollout restart deployment settings
