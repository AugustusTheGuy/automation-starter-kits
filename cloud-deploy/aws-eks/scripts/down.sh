#!/usr/bin/env bash
# Deletes everything up.sh made, then asks AWS whether anything that costs money is left.
set -euo pipefail
cd "$(dirname "$0")/.."
export KUBECONFIG="$PWD/.generated/kubeconfig"
AWS_REGION="${AWS_REGION:-$(terraform output -raw region 2>/dev/null || echo us-west-2)}"
name=$(terraform output -raw cluster_name 2>/dev/null || echo relay-eks)
export AWS_REGION

# Kubernetes made the load balancer, so Terraform does not know it. It has to go first, or the
# network cannot be deleted.
if kubectl get ns relay >/dev/null 2>&1; then
  kubectl -n relay delete ingress --all --timeout=5m
fi
terraform destroy # shows the plan and asks

echo "== is anything left?"
left=0
check() { # check <what> <aws command that prints ids>
  local ids; ids=$("${@:2}" --output text) || { echo "could not check: $1"; left=1; return; }
  if [ -z "$ids" ] || [ "$ids" = None ]; then echo "none  $1"; else echo "LEFT  $1: $ids"; left=1; fi
}
tag="Name=tag:Project,Values=$name"
check "clusters" aws eks list-clusters --query "clusters[?@=='$name']"
check "instances" aws ec2 describe-instances --filters "$tag" Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId'
check "volumes" aws ec2 describe-volumes --filters "$tag" --query 'Volumes[].VolumeId'
check "NAT gateways" aws ec2 describe-nat-gateways --filter "$tag" Name=state,Values=pending,available --query 'NatGateways[].NatGatewayId'
check "public addresses" aws ec2 describe-addresses --filters "$tag" --query 'Addresses[].AllocationId'
check "networks" aws ec2 describe-vpcs --filters "$tag" --query 'Vpcs[].VpcId'
check "load balancers" aws elbv2 describe-load-balancers --query "LoadBalancers[?starts_with(LoadBalancerName,'k8s-relay-')].LoadBalancerName"
check "databases" aws rds describe-db-instances --query "DBInstances[?DBInstanceIdentifier=='$name'].DBInstanceIdentifier"
check "database snapshots" aws rds describe-db-snapshots --query "DBSnapshots[?DBInstanceIdentifier=='$name'].DBSnapshotIdentifier"
check "secrets" aws secretsmanager list-secrets --filters "Key=name,Values=$name" --query 'SecretList[].Name'
check "image repositories" aws ecr describe-repositories --query "repositories[?starts_with(repositoryName,'$name/')].repositoryName"
if [ "$left" != 0 ]; then echo "Remove what is listed above in the AWS console, then run this again."; exit 1; fi
echo "All gone."
