# Running go-relay like a production service

What it takes to run this relay as several copies that survive failure, and proof of how well that works. Everything here ran in a **local lab**: Kubernetes (k3s) on one Mac, with four nodes as containers. It has no production users.

- **[Objectives](SLO.md):** what "working" means for a sender, and when someone gets paged.
- **[Drill results](results/README.md):** eight planned failures under live traffic, with measured impact.
- **[Incidents](incidents):** what the drills found, including [my own monitoring mistake](incidents/003-monitoring-was-blind.md).
- **[Runbooks](runbooks):** one for every alert.
- **[Decisions](decisions):** the options, the choice, and what it costs.

## Results (2026-12-23)

| Drill | Events | Failed requests | Last failure after | Events lost | Delivered twice | p95 | First alert |
|---|---|---|---|---|---|---|---|
| One relay pod is killed without warning (`pod-kill`) | 4,500 | 0 of 4,950 | - | 0 | 0 | 22 ms | none |
| A normal release replaces every pod (`good-release`) | 6,000 | 0 of 6,600 | - | 0 | 0 | 22 ms | none |
| A node is emptied for maintenance (`node-drain`) | 6,000 | 0 of 6,600 | - | 0 | 0 | 22 ms | none |
| A node loses power (`node-loss`) | 10,500 | 2,358 of 13,908 | 17.5 s | 0 | 0 | 22 ms | NodeNotReady, 35.6 s |
| A release with a wrong setting never becomes ready (`bad-release`) | 7,500 | 0 of 8,250 | - | 0 | 0 | 22 ms | none |
| An unsigned sender opens 100 large requests at once (`large-bodies`) | 6,000 | 0 of 6,600 | - | 0 | 0 | 28 ms | RelayRefusingLargeRequests, 20.7 s |
| Traffic rises to seven times normal (`surge`) | 7,500 | 0 of 8,250 | - | 0 | 0 | 22 ms | none |
| The database is down for 30 seconds (`database-outage`) | 7,500 | 16,209 of 24,459 | 37.5 s | 0 | 0 | 2014 ms | RelayStoreUnavailable, 22.4 s |

"Failed requests" counts every attempt. Senders try again, so a failed request is a delay, not a loss.

- **Six of eight faults were invisible to senders.** Among them: a killed pod, node maintenance, a broken release that rolled itself back, and seven times the normal traffic (700 requests a second, also without a failure).
- **A lost node** costs about 18 seconds, until Kubernetes gives up on it ([incident 2](incidents/002-node-loss.md)).
- **A database outage** stops keyed events for as long as it lasts. That is a choice: a late event is better than a double one ([decision 2](decisions/002-refuse-when-the-database-is-down.md)). All 7,500 events arrived once, at most 8 seconds after the database was back.
- **Large requests** used to take everything down: 4,823 failures before the fix, 0 after ([incident 1](incidents/001-large-requests.md)).

![Grafana during the drills](results/dashboard.png)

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

- **Wait about five minutes after `up.sh` before you trust response times.** Two runs right after creating the lab had single seconds with a p95 of about 1 s (overall p95 497 and 243 ms), with no failed requests. The stalls went away as disk activity from the setup faded. That fits a database waiting for a busy disk, but I did not prove it.
- One machine. Real networks, disks and zones fail in more ways than a container does.
- The traffic is synthetic, and the receiver answers at once. A slow receiver would tie up more memory and database claims.
- The lab's database is a single pod. The [AWS version](../../cloud-deploy/aws-eks) uses RDS and can add a standby.
