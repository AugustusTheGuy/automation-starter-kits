#!/bin/sh
# expect: does not answer
set -e
# There are two faults. This fixes the first one.
kubectl -n "$NS" patch service shop -p '{"spec": {"selector": {"role": "web"}}}'
