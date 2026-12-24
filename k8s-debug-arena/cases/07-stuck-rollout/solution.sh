#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch deployment gateway -p '{"spec": {"strategy": {"rollingUpdate": {"maxSurge": 0, "maxUnavailable": 1}}}}'
