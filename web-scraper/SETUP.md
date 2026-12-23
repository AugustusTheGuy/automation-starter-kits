# Setup — web-scraper

1. `pip install -r requirements.txt`
2. Edit `config.json`. Leave `"engine": "httpx"` unless the site needs JavaScript; for `"playwright"`, also run `playwright install chromium`.
3. `python scraper.py`

`"dry_run": true` prints the first rows without writing a file. The run stops, and exits with code 1, on a block page or an HTTP error.
