# solana-wallet-alerts-rs

Read-only Rust port of `solana-wallet-alerts/alert.py`, including `--registry`. It holds no key and signs nothing. There is no second devnet deploy.

## Usage

This is an RPC client, not an RPC node. Each pass calls `getSignaturesForAddress` with limit 5 for every watched address. `getTransaction` is called only when `MIN_SOL` or `MINT_ALLOWLIST` is set. `--registry` adds one `getProgramAccounts` call at start. The default RPC is mainnet, matching `alert.py`; for a devnet registry, set `SOLANA_RPC=https://api.devnet.solana.com`. Public RPC endpoints rate-limit.

```bash
SOLANA_RPC=https://api.devnet.solana.com DRY_RUN=1 \
  cargo run -- --registry <registry-pubkey>
```

`DRY_RUN` defaults to 1. `KILL` or `KILL_SWITCH=1` stops the loop. `seen.json` drops entries after 7 days. Unknown arguments exit with code 2. Errors are printed without URLs, because those can hold the bot token or an RPC API key.

## Verified

- 2026-12-23: `cargo test --locked`, 16 passed; `cargo clippy --all-targets`, no warnings.
- 2026-11-13: a devnet poll with `DRY_RUN=1` printed `watching 1 dry=true` and five `[DRY]` lines. The first version rejected 44-character addresses because of a base58 carry bug; `pubkey_rules_match_the_python_bot` covers it.
