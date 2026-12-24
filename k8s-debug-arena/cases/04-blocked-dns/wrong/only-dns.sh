#!/bin/sh
# expect: cannot reach ledger
set -e
# The name resolves now, but the port is still wrong.
kubectl -n "$NS" patch networkpolicy report --type=json -p '[
  {"op": "add", "path": "/spec/egress/-", "value": {"ports": [{"port": 53, "protocol": "UDP"}, {"port": 53, "protocol": "TCP"}]}}]'
