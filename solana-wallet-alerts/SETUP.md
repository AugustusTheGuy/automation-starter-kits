# Setup — solana-wallet-alerts

Alerts on new signatures for public addresses. Remembers signatures for 7 days, stops on a `KILL` file, and filters with `MIN_SOL` and `MINT_ALLOWLIST` when you set them. No key.

The script reads environment variables, not the `.env` file itself, so load the file into the shell first:

```bash
cp .env.example .env            # then set WATCH_ADDRESSES
pip install -r requirements.txt
set -a; . ./.env; set +a
python alert.py
```
