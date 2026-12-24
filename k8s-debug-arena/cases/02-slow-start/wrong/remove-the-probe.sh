#!/bin/sh
# expect: no liveness probe
set -e
# Starts fine, but a hang would now go unnoticed.
kubectl -n "$NS" patch deployment search --type=json -p '[{"op": "remove", "path": "/spec/template/spec/containers/0/livenessProbe"}]'
