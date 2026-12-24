#!/usr/bin/env bash
# Writes .generated/manifests.yaml and .generated/values.yaml from Terraform's outputs (JSON on
# stdin). Kept apart from up.sh so that CI can check the result without an AWS account.
# Usage: terraform output -json | scripts/render.sh <image tag>
set -euo pipefail
cd "$(dirname "$0")/.."
tag="${1:?usage: render.sh <image tag>}"
json=$(cat)
# Read everything first: a value that is missing here stops the script, but inside the texts below
# it would only leave a gap.
out() { jq -er ".$1" <<<"$json"; }
region=$(out region.value)
cluster=$(out cluster_name.value)
allowed_cidrs=$(out allowed_cidrs.value)
database_host=$(out database_host.value)
database_secret=$(out database_secret_arn.value)
hmac_secret=$(out hmac_secret_arn.value)
relay_image=$(out 'repositories.value["go-relay"]')
loadgen_image=$(out 'repositories.value.loadgen')
public_cidrs=$(out 'public_cidrs.value | tojson')
database_cidrs=$(out 'database_cidrs.value | map({ipBlock: {cidr: .}}) | tojson')
dir="${GENERATED:-.generated}"
mkdir -p "$dir"

cat > "$dir/manifests.yaml" <<YAML
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata: { name: relay, namespace: relay }
spec:
  provider: aws
  parameters:
    usePodIdentity: "true"
    region: $region
    objects: |
      - objectName: "$database_secret"
        jmesPath: [{ path: password, objectAlias: database-password }]
      - objectName: "$hmac_secret"
        objectAlias: hmac
  secretObjects:
    - secretName: relay-auth
      type: Opaque
      data: [{ objectName: hmac, key: RELAY_HMAC_SECRET }]
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: relay
  namespace: relay
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/inbound-cidrs: $allowed_cidrs
    alb.ingress.kubernetes.io/healthcheck-path: /readyz
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "5"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "2"
    alb.ingress.kubernetes.io/healthy-threshold-count: "2"
    alb.ingress.kubernetes.io/target-group-attributes: deregistration_delay.timeout_seconds=20
    alb.ingress.kubernetes.io/tags: Project=$cluster
spec:
  ingressClassName: alb
  # Plain HTTP, open to allowed_cidrs only. HTTPS needs a domain name and an ACM certificate.
  rules:
    - http:
        paths:
          - { path: /, pathType: Prefix, backend: { service: { name: demo-go-relay, port: { name: http } } } }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: sink, namespace: ops }
spec:
  selector: { matchLabels: { app: sink } }
  template:
    metadata: { labels: { app: sink } }
    spec:
      nodeSelector: { role: ops }
      containers:
        - name: sink
          image: $loadgen_image:$tag
          args: [sink]
          ports: [{ containerPort: 8081 }]
          resources: { requests: { cpu: 50m, memory: 64Mi }, limits: { memory: 256Mi } }
YAML

cat > "$dir/values.yaml" <<YAML
image: { repository: $relay_image, tag: "$tag" }
serviceAccount: { create: false, name: demo-go-relay }
existingSecret: relay-auth # kept up to date from Secrets Manager
database:
  url: "postgres://relay@$database_host:5432/relay?sslmode=verify-full&sslrootcert=/etc/rds/ca.pem&pool_max_conns=6"
env: { FORWARD_URL: "http://sink.ops/" }
extraEnv: [{ name: DATABASE_PASSWORD_FILE, value: /etc/relay-secrets/database-password }]
extraVolumeMounts:
  - { name: secrets, mountPath: /etc/relay-secrets, readOnly: true }
  - { name: rds-ca, mountPath: /etc/rds, readOnly: true }
extraVolumes:
  - name: secrets
    csi: { driver: secrets-store.csi.k8s.io, readOnly: true, volumeAttributes: { secretProviderClass: relay } }
  - { name: rds-ca, configMap: { name: rds-ca } }
autoscaling: { enabled: true, minReplicas: 3, maxReplicas: 8 }
drainDelay: 15s # an ALB takes longer to stop sending than a Service does
resources:
  requests: { cpu: 50m, memory: 32Mi }
  limits: { cpu: 500m, memory: 64Mi }
networkPolicy:
  enabled: true
  allowFromNamespaces: [ops]
  allowFromCIDRs: $public_cidrs # where the load balancer lives
  egress:
    - to: [{ namespaceSelector: { matchLabels: { kubernetes.io/metadata.name: ops } } }]
      ports: [{ port: 8081 }]
    - to: $database_cidrs
      ports: [{ port: 5432 }]
YAML
