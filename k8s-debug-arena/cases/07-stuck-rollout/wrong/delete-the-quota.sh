#!/bin/sh
# expect: team is gone
set -e
kubectl -n "$NS" delete resourcequota team
