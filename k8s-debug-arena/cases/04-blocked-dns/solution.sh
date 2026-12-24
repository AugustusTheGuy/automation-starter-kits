#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch networkpolicy report --type=merge -p '{"spec": {"egress": [
  {"to": [{"podSelector": {"matchLabels": {"app": "ledger"}}}], "ports": [{"port": 8080}]},
  {"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}, "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}}}],
   "ports": [{"port": 53, "protocol": "UDP"}, {"port": 53, "protocol": "TCP"}]}]}}'
