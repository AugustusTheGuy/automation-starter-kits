# Running go-relay like a production service

What it takes to run this relay as several copies that survive failure, and proof of how well that works. Everything here ran in a **local lab**: Kubernetes (k3s) on one Mac, with four nodes as containers. It has no production users.

- **[Objectives](SLO.md):** what "working" means for a sender, and when someone gets paged.
- **[Drill results](results/README.md):** eight planned failures under live traffic, with measured impact.
- **[Incidents](incidents):** what the drills found, including [my own monitoring mistake](incidents/003-monitoring-was-blind.md).
- **[Runbooks](runbooks):** one for every alert.
- **[Decisions](decisions):** the options, the choice, and what it costs.

DRILLS

## How a drill works

`gameday.py` sends 100 signed events a second and repeats some of them on purpose. After 15 seconds it breaks something. Senders retry with the same key, as real webhook senders do. At the end it compares what senders were promised with what the receiving end counted. So it can tell a slow recovery from a lost event, and a retry from a second delivery.

A drill does not start unless every pod is ready, monitoring sees every pod, and no alert is firing. It records nothing if the fault itself did not happen. Both rules exist because of [incident 3](incidents/003-monitoring-was-blind.md).

## Try it

Needs Docker with 4 CPUs and 6 GB of memory, `k3d`, `kubectl`, `helm` and Python 3.10 or later.

```bash
ops/lab/up.sh                         # about 3 minutes
ops/gameday.py run pod-kill           # or: run all (about 25 minutes, mostly waiting for calm)
kubectl -n ops port-forward svc/grafana 3000
ops/lab/down.sh
```

## Limits

- One machine. Real networks, disks and zones fail in more ways than a container does.
- The traffic is synthetic, and the receiver answers at once. A slow receiver would tie up more memory and database claims.
- The lab's database is a single pod. The [AWS version](../../cloud-deploy/aws-eks) uses RDS and can add a standby.
