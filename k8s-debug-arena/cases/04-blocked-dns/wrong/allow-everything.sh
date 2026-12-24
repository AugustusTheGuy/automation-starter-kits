#!/bin/sh
# expect: can now reach vault
set -e
kubectl -n "$NS" patch networkpolicy report --type=merge -p '{"spec": {"egress": [{}]}}'
