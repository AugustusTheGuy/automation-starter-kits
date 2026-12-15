# evm-watch-registry

A Solidity port of this repo's Anchor watch-registry program ([`solana-watch-registry/`](../solana-watch-registry)), tested with Foundry.

Built in December 2026 as a demonstration. It has not been deployed to any network and holds no funds.

## Rules (same as the Anchor version)

- Each address can create one registry (`initRegistry`); a second call reverts `RegistryExists`.
- Only the registry's authority can add, remove or pause; there is no admin key. In the Anchor version this is the PDA seed plus `has_one = authority`; here registries are keyed by `msg.sender`.
- A target can be watched once per registry (Anchor: duplicate PDA init fails; here `AlreadyWatched`).
- A paused registry rejects `addWatch` (`Paused`); unpausing restores it.
- Events for every state change; custom errors instead of revert strings.

## Run

```bash
curl -L https://foundry.paradigm.xyz | bash && foundryup
cd evm-watch-registry
forge test -vv
forge test --gas-report
```

The tests declare the few Foundry cheatcodes they use (`prank`, `startPrank`, `expectRevert`, `expectEmit`) in a small interface, so no `forge-std` submodule is needed.

## Measured (Linux box, forge 1.10.1, solc 0.8.28, 2026-12-14)

`forge test`: 8 passed, 0 failed — init + add with event check, double init, second signer isolation, duplicate rejection, pause/unpause, remove and re-add, zero-address target, and a fuzz test (1,000 runs) that any non-zero target can be added exactly once.

Gas from `forge test --gas-report` (optimizer on, 200 runs): `addWatch` median 52,318; `initRegistry` median 44,953; `removeWatch` median 29,948; `setPaused` median 28,183. Runtime bytecode 1,836 bytes.

`forge build` prints one lint note (`missing-events-access-control` on `removeWatch`); `WatchRemoved` is emitted on the next line, so it is left as is.
