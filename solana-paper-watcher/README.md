# solana-paper-watcher

Alerts for public Solana addresses, with an optional paper quote from Jupiter's public API. No private key, no signing.

- Dry run by default: prints the exact alert before Telegram is enabled
- Kill switch (`touch KILL` or `KILL_SWITCH=1`)
- Seen signatures are saved and expire after 7 days, so a restart does not repeat alerts
- An alert that Telegram did not accept is tried again on the next poll
- RPC list with automatic fallback
- When `MIN_SOL` or a mint allowlist is set, a passing alert includes that note
- Coordinated flag when one signature hits several watched wallets
- Refuses to start if `LIVE=1`; nothing here can sign
- JSON log plus console. RPC URLs and the bot token are kept out of the logs

## Run

The script reads environment variables, not the `.env` file itself, so load the file into the shell first:

```bash
cp .env.example .env            # then set WATCH_ADDRESSES
pip install -r requirements.txt
set -a; . ./.env; set +a
python agent.py
```

Set `DRY_RUN=0` only after the printed alerts look right.

## Out of scope

Live signing, private-key handling and custody wallets.
