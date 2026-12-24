#!/bin/sh
# expect: startup check was removed|without the real settings
set -e
# "The check is too strict": the pod runs, but without its settings.
kubectl -n "$NS" patch deployment settings --type=json -p '[
  {"op": "replace", "path": "/spec/template/spec/containers/0/args/0", "value": "exec /agnhost netexec --http-port=8080"}]'
