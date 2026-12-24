# aws-eks: go-relay on EKS with RDS

The relay from [`go-relay/`](../../go-relay) on Amazon EKS, with PostgreSQL on RDS, built to be created, broken on purpose, measured and deleted on the same day.

Built in December 2026 as a demonstration. **It has not run on a live AWS account yet.** What has been checked without one is listed under *Verified*.

```
 your IP only ──> load balancer ──> relay pods (3 to 8, two zones) ──> RDS PostgreSQL
                  public subnets     private subnets                    database subnets
                                          │                             no route out
                                          └─ secrets: Secrets Manager, through Pod Identity
```

## What it sets up

| Concern | How |
|---|---|
| Network | Three subnet layers in two zones. Only the load balancer and the NAT gateway have public addresses. The Kubernetes API and the load balancer accept your IP address only |
| Identity | No access keys anywhere. Each workload has its own role through EKS Pod Identity. The relay's role can read two secrets and nothing else. Pods cannot reach the node's credentials |
| Database password | RDS creates it and rotates it every seven days. It never appears in Terraform state or in a Kubernetes Secret. The relay reads the mounted file for each new connection, so a rotation needs no restart |
| Database traffic | TLS with the certificate checked (`verify-full`), and `rds.force_ssl` on the server |
| Network policy | Enforced by the VPC CNI. EKS ignores NetworkPolicy objects unless this is switched on, so a test checks the setting |
| Releases | New pods count as ready once the load balancer sends to them. Old pods keep serving for 15 seconds while it stops |
| Cost control | A monthly budget with email alerts, small instances from the free-plan list, one NAT gateway, and a teardown that asks AWS what is left |

`production = true` adds a standby database, a NAT gateway per zone, 14 days of backups, and protection against deletion.

## Cost

About **0.40 USD an hour**, from list prices seen in December 2026: EKS 0.10, two `c7i-flex.large` 0.17, NAT gateway 0.045, load balancer 0.0225, `db.t4g.micro` 0.016, three public IPv4 addresses 0.015, plus disks and traffic. Four hours is under 2 USD. **Left running, it is about 290 USD a month**, so run `down.sh` the same day.

## Run it

Needs `aws` 2.32 or later, `terraform`, `kubectl`, `helm`, `docker` with buildx, and `jq`.

```bash
cd cloud-deploy/aws-eks
aws login                                        # opens the browser; no access keys
ALERT_EMAIL=you@example.com scripts/up.sh        # 20 to 30 minutes; shows the plan and asks first
scripts/evidence.sh                              # writes evidence/live-run.md, identifiers removed
scripts/gameday.sh run pod-kill good-release node-drain node-loss bad-release database-outage
scripts/down.sh                                  # shows the plan, asks, deletes, then checks
```

`gameday.sh` runs the same [failure drills](../../go-relay/ops) as the local lab. Here, `node-loss` terminates an EC2 instance and `database-outage` reboots the RDS instance.

`down.sh` deletes the load balancer first. Kubernetes created it, so Terraform does not know about it, and the network cannot be deleted while it exists. Afterwards it asks AWS for clusters, instances, disks, gateways, addresses, databases, snapshots, secrets and images, and fails if anything is left.

## Verified (2026-12-23, without an AWS account)

- `terraform validate`, and `terraform test` with a simulated provider: 11 of 11 runs pass.
- The tests can fail: making the database public, giving the relay's role a wildcard, letting pods reach node credentials, and using one NAT gateway in production were each caught.
- `tests/render_test.sh`: the Kubernetes manifests and Helm values, made from sample outputs, pass `kubeconform`, and the relay and its migration job both get the secret, the certificate and the right identity.
- Password rotation: a Go test against a real PostgreSQL server starts with a wrong password file, replaces it, and connects without a restart.

An attempt to apply everything to a local AWS simulator (moto) failed: it does not support EKS add-ons, and the Terraform provider crashed on its RDS and budget answers. It is not counted as a check.

## Known limits

- Plain HTTP at the load balancer. HTTPS needs a domain name. The IP allow-list limits who can reach it.
- Terraform state is local. A team would use an S3 backend with locking.
- The add-on's settings for secret rotation and syncing follow the driver's Helm chart. AWS documents the schema only through its API, so the first live run has to confirm them.
- Deploys run from a laptop. The [App Runner version](../aws) has keyless deploys from GitHub Actions.
