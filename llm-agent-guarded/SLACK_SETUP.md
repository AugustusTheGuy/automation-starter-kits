# Slack bot setup (slack_bot.py)

Built in December 2026 as a demonstration. It has not been installed in a real workspace yet; the tests below use signed fake requests and a local fake of the Slack Web API, so no Slack credentials were used.

## What it does

1. Someone mentions the bot with a question.
2. The bot runs the guarded, schema-validated agent loop (`core.py`) over the docs folder.
3. If it has an answer, it posts it as a held draft with Block Kit **Approve** and **Reject** buttons. Refusals (secrets, out-of-scope) are posted directly.
4. Only users in `SLACK_APPROVERS` can approve. Approving replaces the draft with the released answer; each draft can be decided once.

Every HTTP request is checked with Bolt's request-signature verification (`X-Slack-Signature`, HMAC-SHA256 of `v0:timestamp:body` with the signing secret; requests older than 5 minutes are rejected).

## Create the Slack app (free workspace is fine)

1. https://api.slack.com/apps → Create New App → From scratch.
2. OAuth & Permissions → Bot Token Scopes: `app_mentions:read`, `chat:write`. Install to the workspace and copy the Bot User OAuth Token (`xoxb-...`).
3. Basic Information → copy the Signing Secret.
4. Either:
   - **Socket Mode** (no public URL): enable Socket Mode, create an app-level token with `connections:write` (`xapp-...`), and subscribe to the `app_mention` bot event. Interactivity works over the socket.
   - **HTTP**: Event Subscriptions → Request URL `https://<your-host>/slack/events`, subscribe to `app_mention`; Interactivity → Request URL `https://<your-host>/slack/events`.
5. Run:

```bash
cd llm-agent-guarded
pip install -r requirements-dev.txt
export SLACK_BOT_TOKEN=xoxb-...  SLACK_SIGNING_SECRET=...  SLACK_APPROVERS=U0123ABC
python slack_bot.py                       # HTTP on :3000
SLACK_APP_TOKEN=xapp-... python slack_bot.py   # Socket Mode
```

Keep tokens in your shell or a secrets manager, never in the repo.

## Tests (measured 2026-12-14, slack_bolt 1.31.1)

`python -m pytest -q tests/test_slack_bot.py`: 7 passed. Covered: a bad signature and a 10-minute-old timestamp both return 401 with no Slack call; a mention posts a held answer with Approve/Reject buttons; a secret request is refused without buttons; a non-approver gets an ephemeral "not on the approver list" and the draft stays held; an approver releases it with `chat.update` once and a second click is refused; Reject updates the message and clears the draft.
