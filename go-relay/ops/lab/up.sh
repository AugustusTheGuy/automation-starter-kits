#!/usr/bin/env bash
# Creates the whole lab: cluster, database, monitoring, relay. Needs docker, k3d, kubectl and helm.
set -euo pipefail
cd "$(dirname "$0")/../.."
docker build -q -t go-relay:lab . && docker build -q --target loadgen -t loadgen:lab .
k3d cluster list relay-lab >/dev/null 2>&1 || k3d cluster create --config ops/lab/k3d.yaml --wait
k3d image import -c relay-lab go-relay:lab loadgen:lab
kubectl apply -f ops/lab/base.yaml
kubectl apply -k ops/monitoring
kubectl -n ops rollout status statefulset/postgres --timeout=180s
helm upgrade --install demo deploy/helm/go-relay -n relay -f ops/lab/values.yaml --wait --timeout 120s
kubectl -n ops wait --for=condition=Available deploy --all --timeout=180s
kubectl get pods -A -o wide
