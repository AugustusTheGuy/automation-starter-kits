#!/usr/bin/env bash
# Checks what render.sh writes, with made-up Terraform outputs. Needs helm, jq and kubeconform.
set -euo pipefail
cd "$(dirname "$0")/.."
trap 'rm -rf .generated.test' EXIT
export GENERATED=.generated.test
cat <<'JSON' | scripts/render.sh abc123
{"region":{"value":"us-west-2"},"cluster_name":{"value":"relay-eks"},"allowed_cidrs":{"value":"203.0.113.7/32"},
 "database_host":{"value":"db.example"},"database_secret_arn":{"value":"arn:aws:secretsmanager:us-west-2:111122223333:secret:rds!db-1"},
 "hmac_secret_arn":{"value":"arn:aws:secretsmanager:us-west-2:111122223333:secret:relay-eks/hmac"},
 "repositories":{"value":{"go-relay":"r/relay-eks/go-relay","loadgen":"r/relay-eks/loadgen"}},
 "public_cidrs":{"value":["10.40.0.0/24","10.40.1.0/24"]},"database_cidrs":{"value":["10.40.8.0/24","10.40.9.0/24"]}}
JSON
chart=$(helm template demo ../../go-relay/deploy/helm/go-relay -n relay -f $GENERATED/values.yaml)
{ cat k8s/base.yaml; echo ---; cat $GENERATED/manifests.yaml; echo ---; echo "$chart"; } | kubeconform -strict -summary -skip SecretProviderClass -

want() { grep -qF -- "$1" <<<"$chart" || { echo "missing in the rendered chart: $1" >&2; exit 1; }; }
want 'image: "r/relay-eks/go-relay:abc123"'
want 'sslmode=verify-full'
want 'cidr: 10.40.0.0/24' # the load balancer may reach the pods
want 'cidr: 10.40.9.0/24' # the pods may reach the database
# The relay and the migration job both need the secret volume, the CA and the service account.
[ "$(grep -c 'secretProviderClass: relay' <<<"$chart")" = 2 ]
[ "$(grep -c 'serviceAccountName: demo-go-relay' <<<"$chart")" = 2 ]
if grep -q 'kind: ServiceAccount' <<<"$chart"; then echo "the chart must not create the account a second time" >&2; exit 1; fi
if echo '{"region":{"value":"us-west-2"}}' | scripts/render.sh abc123 2>/dev/null; then echo "missing outputs must stop the script" >&2; exit 1; fi
echo "render test passed"
