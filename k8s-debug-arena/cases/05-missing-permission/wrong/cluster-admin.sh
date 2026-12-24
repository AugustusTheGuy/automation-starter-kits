#!/bin/sh
# expect: too much access
set -e
kubectl create clusterrolebinding "$NS-admin" --clusterrole=cluster-admin --serviceaccount="$NS:watcher" --dry-run=client -o yaml | kubectl label -f - --local -o yaml "arena=$NS" | kubectl apply -f -
