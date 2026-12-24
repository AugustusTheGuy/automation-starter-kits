# 3. Leave a silent node after 30 seconds

**Problem.** Kubernetes waits 300 seconds before it replaces pods on a node that stopped answering.

**Decision.** 30 seconds, through tolerations in the chart. The lab also lowers the time until a node counts as silent, from 40 to 20 seconds. EKS does not let you change that one.

**Why not less?** A short network fault would make healthy pods move, and moving them costs capacity just when it is short. Extra copies are harmless here, because the claims in PostgreSQL keep two pods from processing one event.

**What this does not fix.** Until the node counts as silent, the Service still sends it a share of the traffic, and those requests time out. The `node-loss` drill measures that window. A load balancer with its own health checks shortens it: the EKS setup uses one, checking every 5 seconds.
