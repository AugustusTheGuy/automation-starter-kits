# solana-watch-registry

Anchor program that stores a watch list for `solana-wallet-alerts`. Devnet only.

Program id: `Cy8SDxDGjFoxsiYvePXq67pdfiLgfJurcqUaTPD557a3`

`stake_fee` is not in this build.

## Run the tests

Needs the [Anchor CLI](https://www.anchor-lang.com/docs/installation) 1.2, Agave 4.1 and Node 22.12+.

```bash
npm ci
./scripts/test-local.sh
```

The script builds the program, starts a throwaway validator with the program preloaded at its declared id, and runs [`tests/watch-registry.ts`](tests/watch-registry.ts) with a temporary wallet. It needs no program keypair and touches no Solana CLI config. CI runs the same script (job `anchor`).

The four tests cover init and add, rejection of a second signer, rejection of a duplicate PDA, and pause, unpause and remove.

## Versions

| | Anchor | Notes |
|---|---|---|
| Source in this folder | 1.2.2 | Upgraded 2026-12-23 to clear dependency advisories. Accounts, instructions and discriminators are unchanged: the generated IDL is identical to the 0.32 build apart from its metadata. |
| Program on devnet | 0.32.1 | Deployed 2026-11-12 and not redeployed since. |

Anchor 1.2 creates accounts with a newer system instruction. On an Agave 3.1 test validator that instruction is not available, and adding a duplicate fails with `invalid instruction data` instead of `already in use`; hence the Agave 4.1 requirement.

## Devnet deploy

Deployed on 2026-11-12 with `anchor deploy --provider.cluster devnet`. Signature `3SeJchDqaDXfrvXv17sGiaZHJDnKP5xQsPzKhxuhuwTqNwLosu9aBot2Ah7F4GdDeN9bGs5fAUasRvAe9Nw4F5PS`. A follow-up `getAccountInfo` returned `executable: true`. Explorer: https://explorer.solana.com/address/Cy8SDxDGjFoxsiYvePXq67pdfiLgfJurcqUaTPD557a3?cluster=devnet

The provider wallet is `deploy-wallet.json` (gitignored), public key `Fe2dGytY15xzbqL23RBTT9wCG85CHGtyHCuysiL93uXe`.

## Read the list from the bot

From `automation-starter-kits`:

```bash
SOLANA_RPC=https://api.devnet.solana.com \
python solana-wallet-alerts/alert.py --registry <registry-pubkey>
```

That call is `getProgramAccounts` plus a memcmp filter. It does not open a keypair. `DRY_RUN` still defaults to 1.

Verified: `python -m pytest -q tests/test_registry_watch.py` → 3 passed, exit 0. `python -m unittest discover -s tests -v` runs it with the other offline tests.

## Browser page

`app/` is Vite + TypeScript on `@solana/web3.js` 3. It connects to Phantom's injected provider (`window.phantom.solana`) and hands transactions over as base58 bytes, so the wallet does not depend on the web3.js version that the page bundles. Cluster is devnet. Add, pause and remove are simulated before the sign button enables.

```bash
cd app
npm ci
npm test
npm run build
npx playwright test    # uses the installed Google Chrome
```

Verified 2026-12-23: `tsc --noEmit` clean, `vitest` 7 passed, Playwright 1 passed, `npm audit` 0 vulnerabilities. The provider and the devnet RPC are mocked in the browser test, which checks that nothing is signed until the button is pressed and that the wallet then receives one transaction. It has not been tried with the real extension since the move to web3.js 3.
