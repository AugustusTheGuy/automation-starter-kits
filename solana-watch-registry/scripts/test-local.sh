#!/usr/bin/env bash
# Builds the program, starts a throwaway validator with it preloaded, and runs tests/.
# Needs: Anchor CLI 1.2, Agave 4.1 (solana-test-validator, solana-keygen), Node 22.12+, `npm ci`.
#
# Preloading at the declared program id means the private program keypair is not needed, which
# is why `anchor build` runs with --ignore-keys. RPC_PORT and FAUCET_PORT can be overridden.
set -euo pipefail
cd "$(dirname "$0")/.."

program_id=$(sed -n 's/^declare_id!("\(.*\)");$/\1/p' programs/watch-registry/src/lib.rs)
rpc_port=${RPC_PORT:-8899}
work=$(mktemp -d)
validator=
cleanup() {
  if [ -n "$validator" ]; then kill "$validator" 2>/dev/null || true; wait "$validator" 2>/dev/null || true; fi
  rm -rf "$work"
}
trap cleanup EXIT

anchor build --ignore-keys
npm run typecheck

solana-keygen new --no-bip39-passphrase --silent --outfile "$work/wallet.json"
solana-test-validator --quiet --reset --ledger "$work/ledger" \
  --rpc-port "$rpc_port" --faucet-port "${FAUCET_PORT:-9900}" \
  --mint "$(solana-keygen pubkey "$work/wallet.json")" \
  --bpf-program "$program_id" target/deploy/watch_registry.so >"$work/validator.log" 2>&1 &
validator=$!

url=http://127.0.0.1:$rpc_port
for _ in $(seq 60); do
  # A block height above zero means that the validator is producing blocks, not just listening.
  height=$(solana --url "$url" block-height 2>/dev/null || echo 0)
  if [ "$height" -gt 0 ]; then break; fi
  if ! kill -0 "$validator" 2>/dev/null; then cat "$work/validator.log" >&2; exit 1; fi
  sleep 1
done
[ "$height" -gt 0 ] || { echo "validator did not start" >&2; cat "$work/validator.log" >&2; exit 1; }

ANCHOR_PROVIDER_URL=$url ANCHOR_WALLET="$work/wallet.json" npm test
