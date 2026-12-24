# Incident 2: a dead node cost 20 seconds of failed requests

Found on purpose, by the `node-loss` drill on 2026-12-23, in the local lab. Data: [results](../results/node-loss.json).

## Impact

2,853 of 14,403 requests failed in the 20.5 seconds after a node lost power. All of them succeeded on a later try. No event was lost or delivered twice.

## Timeline (seconds after the fault)

| | |
|---|---|
| 0 | The node stops. The Service keeps sending it a share of the traffic, and those requests time out |
| 20.5 | Last failed request. Kubernetes has marked the node as not ready and removed its pods from the Service |
| 39 | `NodeNotReady` fires |
| 51 | A replacement pod is ready on another node |
| 59 | `RelayBelowMinimumReplicas` fires |

## Cause

Nothing is broken here. Kubernetes has to wait before it calls a node dead, because a missed heartbeat is often only a slow network. During that wait nobody tells the Service.

## What was already done

Without tuning, this takes longer: 40 seconds until the node counts as silent instead of 20, and 300 more until its pods are replaced instead of 30 ([decision 3](../decisions/003-leave-a-silent-node-after-30-seconds.md)).

## What is left

- 20 seconds at this failure rate is far above what a 99.9% objective allows in an hour, but the page did not fire. **The relay's own metrics cannot see requests that never reach a pod.** An outside probe or load balancer metrics would close that gap. On AWS, the load balancer's health checks also shorten the window.
- Both alerts came after the senders' trouble was over. They are useful for repair, not for warning.
