# A node stopped responding

**Alerts:** NodeNotReady

## Look

1. `kubectl get nodes`, then `kubectl describe node <node>`: read *Conditions*.
2. Are the relay's pods starting elsewhere? They wait 30 seconds before they leave a silent node (`nodeFailureTolerationSeconds`).
3. AWS: `aws ec2 describe-instance-status --instance-ids <id>`. The node group replaces a failed instance by itself.

## Act

- The node will not come back: `kubectl delete node <node>`. Its pods move at once.
- It comes and goes: `kubectl cordon <node>`, so nothing new starts there, then find out why.

## Done when

Three relay pods are ready on nodes that work.
