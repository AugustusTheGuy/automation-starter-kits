# k8s-debug-arena

Eight broken Kubernetes setups to diagnose and fix. Each comes with a ticket as a colleague would write it, a grader that checks the running cluster, a reference solution, and the tempting wrong fixes that the grader must reject.

Built in December 2026 as a demonstration.

| # | Ticket | What it trains |
|---|---|---|
| 01 | [The settings service will not start](cases/01-crash-loop/ticket.md) | Reading logs of a crashed container, ConfigMap mounts |
| 02 | [The search service never becomes available](cases/02-slow-start/ticket.md) | Startup, liveness and readiness probes |
| 03 | [The shop is down but every pod is healthy](cases/03-no-endpoints/ticket.md) | Services, selectors, endpoints. Two faults, one hiding the other |
| 04 | [The report job cannot reach the ledger](cases/04-blocked-dns/ticket.md) | Network policies and DNS |
| 05 | [The config watcher logs "forbidden"](cases/05-missing-permission/ticket.md) | RBAC with least privilege |
| 06 | [The audit service is evicted every few minutes](cases/06-full-disk/ticket.md) | Disk limits, evictions, symptom against cause |
| 07 | [Version 2 of the gateway is not rolling out](cases/07-stuck-rollout/ticket.md) | Quotas and rollout strategy |
| 08 | [Node maintenance hangs](cases/08-blocked-maintenance/ticket.md) | Disruption budgets and evictions |

## Try one

Needs Python 3.10+, `kubectl`, and a throwaway cluster that enforces network policies, such as [k3d](https://k3d.io) or [kind](https://kind.sigs.k8s.io). It uses your current `kubectl` context, so check that first.

```bash
./arena.py start 03     # breaks something and prints the ticket
kubectl -n arena-03-no-endpoints get all
./arena.py grade 03     # "Not yet: http://shop does not answer"
./arena.py stop 03
```

Spoilers: `cases/*/notes.md` explains where to look, the cause, the fix, and how to prevent it.

## Why the grader can be trusted

A pod that runs is not proof of a fix. You can stop a crash loop by deleting the check that fails, and you can fix a permission error by handing out administrator rights. So the grader tests the behavior first, and then that nothing was given up on the way: the lock-down is still there, the quota is unchanged, a hang would still be noticed, and the *next* release works too.

`./arena.py selftest` proves it on a real cluster. For every exercise the grader must reject the untouched broken state, reject each wrong fix, and accept the solution. It checks the reason as well: a wrong fix has to fail for what is wrong with it.

## Results (2026-12-23, on a Mac: k3s v1.37.4 with 2 nodes, and kind v1.35.0 with 1 node)

`selftest`: 38 of 38 correct on both: 8 broken states and 22 wrong fixes rejected for the expected reason, 8 solutions accepted. A run takes two to five minutes, depending on the machine.

The self-test earned its keep. It showed that a slow image download could pass for a broken pod, and that in exercise 01 a crashing pod counted as healthy for a moment because it had no readiness probe. Both are fixed.

The first run on GitHub found a third problem, in exercise 04. The grader tested the lock-down by calling the API server, but on a one-node cluster that runs on the pod's own node, and network policies never block traffic to it. So the correct solution was rejected. The grader now calls a port on the cluster's DNS service that no solution should open. That also catches a wrong fix it used to miss: opening all of `kube-system`.
