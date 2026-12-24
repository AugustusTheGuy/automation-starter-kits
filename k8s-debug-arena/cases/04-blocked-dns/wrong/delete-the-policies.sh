#!/bin/sh
# expect: default-deny is gone
set -e
kubectl -n "$NS" delete networkpolicy --all
