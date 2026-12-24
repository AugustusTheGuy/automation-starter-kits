**Look:** from `report`, `curl http://ledger` says `Could not resolve host`. By IP address it times out.

**Cause:** two gaps in the policy. It does not allow DNS, so no name resolves. And it allows port 80, but policies apply to the pod's port, 8080, after the Service has translated the address.

**Fix:** allow port 8080 to `ledger`, and port 53 to the cluster's DNS pods only.

**Prevent:** ship a DNS rule together with every default-deny policy, and test both directions: what must work, and what must stay blocked.
