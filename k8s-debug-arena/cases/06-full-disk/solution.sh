#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" set env deployment/audit KEEP_KB=8192
