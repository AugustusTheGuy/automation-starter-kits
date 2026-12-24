#!/bin/sh
# expect: every pod at once
set -e
# Lets maintenance stop both pods at once.
kubectl -n "$NS" patch pdb payments --type=merge -p '{"spec": {"minAvailable": 0}}'
