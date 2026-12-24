#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch service shop -p '{"spec": {"selector": {"app": "shop", "role": "web"}, "ports": [{"port": 80, "targetPort": "web"}]}}'
