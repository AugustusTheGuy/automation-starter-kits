#!/usr/bin/env bash
# Records what really ran, without account numbers or addresses, in evidence/live-run.md.
set -euo pipefail
cd "$(dirname "$0")/.."
export KUBECONFIG="$PWD/.generated/kubeconfig"
AWS_REGION=$(terraform output -raw region)
export AWS_REGION
name=$(terraform output -raw cluster_name)
db=$(terraform output -raw database_id)
host=$(kubectl -n relay get ingress relay -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
key=$(aws secretsmanager get-secret-value --secret-id "$(terraform output -raw hmac_secret_arn)" --query SecretString --output text)
account=$(aws sts get-caller-identity --query Account --output text)
sa=system:serviceaccount:relay:demo-go-relay
mkdir -p evidence
show() { printf '\n## %s\n\n```\n' "$1"; shift; "$@" 2>&1 || true; printf '```\n'; }
blocked() { # a pod outside the allowed namespaces must not reach the relay
  kubectl -n default run probe --rm -i --restart=Never --quiet --image=curlimages/curl:8.16.0 --command -- \
    curl -sS -m 5 http://demo-go-relay.relay/health && echo "REACHED: the network policy does not work" || echo "blocked, as intended"
}
{
  echo "# Live run on AWS, $(date -u +'%Y-%m-%d %H:%M UTC')"
  show "Cluster" aws eks describe-cluster --name "$name" --query 'cluster.{version:version,status:status,platform:platformVersion,auth:accessConfig.authenticationMode}'
  show "Nodes" kubectl get nodes -L topology.kubernetes.io/zone,node.kubernetes.io/instance-type
  show "Relay pods" kubectl -n relay get pods,hpa,pdb,ingress
  show "Add-ons" aws eks list-addons --cluster-name "$name"
  show "Database" aws rds describe-db-instances --db-instance-identifier "$db" --query 'DBInstances[0].{engine:EngineVersion,class:DBInstanceClass,encrypted:StorageEncrypted,public:PubliclyAccessible,managedPassword:MasterUserSecret.SecretStatus}'
  show "Smoke test through the load balancer" env RELAY_HMAC_SECRET="$key" ../scripts/smoke.sh "http://$host"
  show "Network policy: a pod in another namespace" blocked
  show "May the relay's service account read Kubernetes secrets?" kubectl auth can-i get secrets -n relay --as "$sa"
  show "Alerts firing" sh -c "kubectl get --raw /api/v1/namespaces/ops/services/prometheus:9090/proxy/api/v1/alerts | jq -c '[.data.alerts[]|select(.state==\"firing\")|.labels.alertname]'"
} | ACCOUNT="$account" KEY="$key" perl -pe 's/\Q$ENV{KEY}\E/<key>/g; s/$ENV{ACCOUNT}/<account>/g; s/[\w.-]+\.elb\.amazonaws\.com/<load-balancer>/g; s/\bip-\d+-\d+-\d+-\d+/ip-x/g; s/\b(\d{1,3}\.){3}\d{1,3}\b/<ip>/g' > evidence/live-run.md
cat evidence/live-run.md
