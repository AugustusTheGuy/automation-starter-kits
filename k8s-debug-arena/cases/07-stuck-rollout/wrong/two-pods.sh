#!/bin/sh
# expect: not 3
set -e
# Makes room by running one pod less for good.
kubectl -n "$NS" scale deployment gateway --replicas=2
