#!/usr/bin/env bash
# Post-deploy smoke test for go-relay on Cloud Run, ECS Express Mode or localhost.
# Usage: RELAY_HMAC_SECRET=... scripts/smoke.sh https://<service-url>
# Checks: /health 200, unsigned POST 401, signed POST 200, same Idempotency-Key replays.
set -euo pipefail
url="${1:?usage: smoke.sh <base-url>}"
url="${url%/}"
secret="${RELAY_HMAC_SECRET:?set RELAY_HMAC_SECRET to the value stored in Secret Manager / Secrets Manager}"
key="smoke-$(date +%s)-$$"
body='{"text":"smoke"}'
sig="sha256=$(printf '%s' "$body" | openssl dgst -sha256 -hmac "$secret" | awk '{print $NF}')"

fail() { echo "FAIL: $*" >&2; exit 1; }

code=$(curl -s -o /dev/null -w '%{http_code}' "$url/health")
[ "$code" = 200 ] || fail "/health returned $code"
echo "ok  /health 200"

code=$(curl -s -o /dev/null -w '%{http_code}' -XPOST "$url/" -H 'Content-Type: application/json' -d "$body")
[ "$code" = 401 ] || fail "unsigned POST returned $code (expected 401; is RELAY_HMAC_SECRET wired?)"
echo "ok  unsigned POST 401"

resp=$(curl -s -w '\n%{http_code}' -XPOST "$url/" -H 'Content-Type: application/json' -H "Idempotency-Key: $key" -H "X-Relay-Signature: $sig" -d "$body")
[ "$(tail -n1 <<<"$resp")" = 200 ] || fail "signed POST returned $(tail -n1 <<<"$resp")"
grep -q '"echo":"smoke"' <<<"$resp" || fail "signed POST did not echo the text"
echo "ok  signed POST 200"

hdrs=$(curl -s -D - -o /dev/null -XPOST "$url/" -H 'Content-Type: application/json' -H "Idempotency-Key: $key" -H "X-Relay-Signature: $sig" -d "$body")
grep -qi '^Idempotent-Replay: true' <<<"$hdrs" || fail "repeat with the same Idempotency-Key was not a replay"
echo "ok  idempotent replay"
echo "SMOKE PASSED: $url"
