# cloud-deploy: go-relay on Google Cloud Run and AWS App Runner

Built in December 2026 as a demonstration. **It has not been deployed to a live Google Cloud or AWS account**; everything below was validated without cloud credentials (see *Verified*).

**Looking for Kubernetes?** [`aws-eks/`](aws-eks) runs several copies on EKS with RDS. This page covers the two managed runtimes, which need no cluster.

The same container ([`go-relay/`](../go-relay), distroless, non-root) is described for two managed runtimes, with the same security posture on both:

| Concern | Google Cloud (`gcp/`) | AWS (`aws/`) |
|---|---|---|
| Runtime | Cloud Run v2 service, scale to zero, max instances capped, startup + liveness probes on `/health` | App Runner service, autoscaling config, HTTP health check on `/health` |
| Registry | Artifact Registry with a keep-10 cleanup policy | ECR, immutable tags, scan on push, keep-10 lifecycle |
| Secret (`RELAY_HMAC_SECRET`) | Secret Manager reference; only the runtime service account can read it | Secrets Manager ARN in `runtime_environment_secrets`; instance role may call `GetSecretValue` on that one secret |
| Runtime identity | Dedicated service account (not the default compute SA) | Dedicated instance role; separate ECR access role |
| CI identity | Workload Identity Federation: only `AugustusTheGuy/automation-starter-kits` on `refs/heads/main` can impersonate a deployer with `run.developer`, repo-scoped `artifactregistry.writer`, and `serviceAccountUser` on the runtime SA only | GitHub OIDC role, trust pinned to the same repo and branch; ECR push on one repo, `UpdateService`/`StartDeployment` on one service, `PassRole` limited to App Runner |
| Monitoring | Cloud Run request metrics; probes restart unhealthy instances | CloudWatch alarm on `5xxStatusResponses` (502 = downstream forward failed after retries, 503 = KILL switch), optional SNS action |
| Images | `:latest` and untagged images are rejected by variable validation | `latest` tag rejected by variable validation |

Secret values never enter Terraform state: Terraform creates the secret container and its IAM, and the value is added out of band.

## Deploy (once an account exists)

Both services start from an image and a secret value that must exist first, so apply in two steps: the registry and the secret, then everything else.

```bash
# Google Cloud
cd cloud-deploy/gcp
IMAGE=<region>-docker.pkg.dev/<project>/relay/go-relay:<tag>
terraform init
terraform apply -var project_id=<project> -var image="$IMAGE" \
  -target=google_artifact_registry_repository.relay -target=google_secret_manager_secret.hmac
printf '%s' "$SECRET" | gcloud secrets versions add go-relay-hmac --data-file=-
docker build -t "$IMAGE" ../../go-relay && docker push "$IMAGE"
terraform apply -var project_id=<project> -var image="$IMAGE"

# AWS
cd cloud-deploy/aws
terraform init
terraform apply -var image_tag=<tag> \
  -target=aws_ecr_repository.relay -target=aws_secretsmanager_secret.hmac
aws secretsmanager put-secret-value --secret-id go-relay/hmac --secret-string "$SECRET"
IMAGE=<account>.dkr.ecr.<region>.amazonaws.com/go-relay:<tag>
docker build -t "$IMAGE" ../../go-relay && docker push "$IMAGE"
terraform apply -var image_tag=<tag>
```

Then set repo variables (`GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `AWS_DEPLOY_ROLE_ARN`, `AWS_APPRUNNER_SERVICE_ARN`) and the `RELAY_HMAC_SECRET` secret, and run the **deploy-cloud** workflow ([`.github/workflows/deploy-cloud.yml`](../.github/workflows/deploy-cloud.yml)). It builds the image, pushes it tagged with the commit SHA, rolls out a new Cloud Run revision or swaps only the App Runner image (env, secrets and roles stay as Terraform set them), waits for `RUNNING`, and runs the smoke test.

## Smoke test

```bash
RELAY_HMAC_SECRET=... cloud-deploy/scripts/smoke.sh https://<service-url>
```

Checks `/health` 200, unsigned POST 401 (proves the secret is wired), signed POST 200 with the echoed text, and that repeating the same `Idempotency-Key` is a replay.

## Verified (Linux box, 2026-12-15, Terraform 1.9.8)

- `terraform fmt -check`, `init -backend=false` and `validate` pass for both stacks (google provider ~> 6.0, aws ~> 5.0).
- `terraform test` with mocked providers: **gcp 5/5 runs pass** (runtime identity and probes, Secret Manager reference, public-invoker toggle, deployer least privilege and branch-pinned WIF, `:latest` rejected); **aws 6/6 runs pass** (health check and pinned ECR image, secret never a plain env var, immutable scanned ECR, instance role limited to one secret, deploy role scoped with no wildcard actions, reuse of an existing OIDC provider, `latest` rejected).
- `scripts/smoke.sh` passed against a locally running go-relay binary, and failed (exit 1) when given the wrong secret.
- `actionlint` clean on both workflows. CI job `cloud-iac` repeats all of this on every push.

## Not done

- No live deploy: no Google Cloud or AWS account was used, so there is no public service URL, and the commands above are untested against a real account.
- The idempotency store is in memory per instance, so with more than one instance a repeated key can land elsewhere; set `DATABASE_URL` to share keys through PostgreSQL. [`aws-eks/`](aws-eks) does this; these two setups do not yet.
