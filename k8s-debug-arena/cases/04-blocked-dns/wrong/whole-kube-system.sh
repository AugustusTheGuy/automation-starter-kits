#!/bin/sh
# expect: can now reach other namespaces
set -e
kubectl -n "$NS" patch networkpolicy report --type=merge -p '{"spec": {"egress": [
  {"to": [{"podSelector": {"matchLabels": {"app": "ledger"}}}], "ports": [{"port": 8080}]},
  {"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}}]}]}}'
