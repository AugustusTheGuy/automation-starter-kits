#!/bin/sh
# expect: payments is gone
set -e
kubectl -n "$NS" delete pdb payments
