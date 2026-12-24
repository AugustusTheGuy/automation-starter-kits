#!/bin/sh
# $NS is the namespace of the exercise.
set -e
kubectl -n "$NS" patch pdb payments --type=merge -p '{"spec": {"minAvailable": null, "maxUnavailable": 1}}'
