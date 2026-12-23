# Setup — solana-paper-watcher

Alerts with an optional paper quote, a kill switch and a 7-day seen file. When `MIN_SOL` or a mint allowlist is set, passing alerts include that note. No key.

The script reads environment variables, not the `.env` file itself, so load the file into the shell first:

```bash
cp .env.example .env            # then set WATCH_ADDRESSES
pip install -r requirements.txt
set -a; . ./.env; set +a
python agent.py
```

Set `DRY_RUN=0` only after the printed alerts look right.
