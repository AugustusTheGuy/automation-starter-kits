# The report job cannot reach the ledger

After the security team locked down this namespace, `report` can no longer call `http://ledger`. The lock-down must stay: `report` may talk to `ledger` and to nothing else.
