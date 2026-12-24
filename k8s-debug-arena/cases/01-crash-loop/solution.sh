#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch deployment settings --type=json -p '[
  {"op": "add", "path": "/spec/template/spec/volumes/0/configMap/items", "value": [{"key": "settings.ini", "path": "config.ini"}]}]'
