#!/usr/bin/env bash
# Builds everything on AWS: network, EKS, RDS, relay, monitoring. Takes 20 to 30 minutes.
#   aws login && ALERT_EMAIL=you@example.com scripts/up.sh
# It costs about 0.40 USD an hour until scripts/down.sh has finished.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=$(git rev-parse --show-toplevel)
for t in aws terraform kubectl helm docker jq openssl curl; do command -v "$t" >/dev/null || { echo "install $t first" >&2; exit 1; }; done
account=$(aws sts get-caller-identity --query Account --output text) || { echo "run: aws login" >&2; exit 1; }
export AWS_REGION="${AWS_REGION:-us-west-2}"
# Do not touch the caller's own kubeconfig.
mkdir -p .generated
export KUBECONFIG="$PWD/.generated/kubeconfig"

echo "== infrastructure"
jq -n --arg region "$AWS_REGION" --arg ip "$(curl -fsS https://checkip.amazonaws.com)" --arg email "${ALERT_EMAIL:-}" \
  '{region: $region, allowed_cidrs: ["\($ip)/32"], alert_email: $email}' > lab.auto.tfvars.json
terraform init -input=false
terraform apply # shows the plan and asks
name=$(terraform output -raw cluster_name)
aws eks update-kubeconfig --name "$name" >/dev/null

echo "== signing key"
arn=$(terraform output -raw hmac_secret_arn)
aws secretsmanager get-secret-value --secret-id "$arn" >/dev/null 2>&1 ||
  openssl rand -hex 32 | tr -d '\n' | aws secretsmanager put-secret-value --secret-id "$arn" --secret-string file:///dev/stdin >/dev/null
key=$(aws secretsmanager get-secret-value --secret-id "$arn" --query SecretString --output text)

echo "== images"
tag="$(git -C "$repo" rev-parse --short HEAD)-$(date +%s)"
registry="$account.dkr.ecr.$AWS_REGION.amazonaws.com"
aws ecr get-login-password | docker login --username AWS --password-stdin "$registry"
for target in relay:go-relay loadgen:loadgen; do
  docker buildx build --platform linux/amd64 --provenance=false --target "${target%%:*}" \
    -t "$registry/$name/${target##*:}:$tag" --push "$repo/go-relay"
done

echo "== cluster"
# One node holds monitoring and test traffic. Drills break the other one.
[ -n "$(kubectl get nodes -l role=ops -o name)" ] || kubectl label "$(kubectl get nodes -o name | head -1)" role=ops
helm upgrade --install aws-load-balancer-controller aws-load-balancer-controller --repo https://aws.github.io/eks-charts \
  --version 3.8.0 -n kube-system --set clusterName="$name" --set region="$AWS_REGION" \
  --set vpcId="$(terraform output -raw vpc_id)" --set serviceAccount.name=aws-load-balancer-controller --wait
kubectl apply -f k8s/base.yaml
curl -fsS "https://truststore.pki.rds.amazonaws.com/$AWS_REGION/$AWS_REGION-bundle.pem" |
  kubectl -n relay create configmap rds-ca --from-file=ca.pem=/dev/stdin --dry-run=client -o yaml | kubectl apply -f -
printf '%s' "$key" | kubectl -n ops create secret generic relay-auth --from-file=RELAY_HMAC_SECRET=/dev/stdin --dry-run=client -o yaml | kubectl apply -f -
terraform output -json | scripts/render.sh "$tag"
kubectl apply -f .generated/manifests.yaml
kubectl apply -k "$repo/go-relay/ops/monitoring"

echo "== relay"
helm upgrade --install demo "$repo/go-relay/deploy/helm/go-relay" -n relay -f .generated/values.yaml --wait --timeout 5m
kubectl -n ops wait --for=condition=Available deploy --all --timeout=5m
host=""
for _ in $(seq 60); do
  host=$(kubectl -n relay get ingress relay -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
  [ -n "$host" ] && curl -fsS -m 3 "http://$host/health" >/dev/null 2>&1 && break
  sleep 5
done
RELAY_HMAC_SECRET="$key" ../scripts/smoke.sh "http://$host"
echo "Next: scripts/evidence.sh, scripts/gameday.sh, and scripts/down.sh when done."
