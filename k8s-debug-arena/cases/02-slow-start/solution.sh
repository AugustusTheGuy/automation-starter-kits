#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch deployment search --type=json -p '[
  {"op": "add", "path": "/spec/template/spec/containers/0/startupProbe",
   "value": {"httpGet": {"path": "/healthz", "port": "http"}, "periodSeconds": 2, "failureThreshold": 60}}]'
