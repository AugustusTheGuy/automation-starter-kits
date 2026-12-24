#!/bin/sh
# expect: of 20 requests succeed
set -e
# Finds the web pods, but also the workers, so half of all requests fail.
kubectl -n "$NS" patch service shop --type=json -p '[
  {"op": "replace", "path": "/spec/selector", "value": {"app": "shop"}},
  {"op": "replace", "path": "/spec/ports/0/targetPort", "value": 8080}]'
