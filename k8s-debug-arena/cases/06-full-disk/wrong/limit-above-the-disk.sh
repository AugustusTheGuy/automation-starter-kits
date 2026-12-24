#!/bin/sh
# expect: grows without end|evicted again
set -e
# Rotation is on, but only at 40 MB, on a 20 MB volume.
kubectl -n "$NS" set env deployment/audit KEEP_KB=40960
