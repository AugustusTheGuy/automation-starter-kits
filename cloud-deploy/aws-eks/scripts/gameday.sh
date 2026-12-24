#!/usr/bin/env bash
# Runs the failure drills of go-relay/ops against EKS. Usage: scripts/gameday.sh run all
set -euo pipefail
cd "$(dirname "$0")/.."
KUBECONFIG="$PWD/.generated/kubeconfig"
GAMEDAY_VALUES="$PWD/.generated/values.yaml"
GAMEDAY_RESULTS="$PWD/evidence/drills"
LOADGEN_IMAGE=$(kubectl --kubeconfig "$KUBECONFIG" -n ops get deploy sink -o jsonpath='{.spec.template.spec.containers[0].image}')
EKS_DATABASE=$(terraform output -raw database_id)
AWS_REGION=$(terraform output -raw region)
export KUBECONFIG GAMEDAY_VALUES GAMEDAY_RESULTS LOADGEN_IMAGE EKS_DATABASE AWS_REGION
exec ../../go-relay/ops/gameday.py "$@"
