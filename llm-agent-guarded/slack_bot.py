"""
Slack bot for the guarded agent (Slack Bolt for Python, Block Kit).

Mention the bot with a question. It runs the schema-validated agent loop from core.py and, if it has
an answer, posts it as a *held* message with Approve / Reject buttons. Only an approver can release
it; the released message replaces the held one. Refusals are posted directly.

Security:
- HTTP mode: every request is checked by Bolt's request-signature verification (X-Slack-Signature,
  HMAC-SHA256 over v0:timestamp:body with the signing secret, 5-minute replay window).
- SLACK_APPROVERS (comma-separated user IDs) limits who can approve. Empty = anyone in the channel.

Env: SLACK_BOT_TOKEN, SLACK_SIGNING_SECRET, SLACK_APPROVERS, optional SLACK_APP_TOKEN for Socket Mode.
Run:  python slack_bot.py          (HTTP on PORT, default 3000, events at /slack/events)
      SLACK_APP_TOKEN=xapp-... python slack_bot.py   (Socket Mode, no public URL needed)
"""
from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from slack_bolt import App

from core import Docs, model_from_env, run_agent

DOCS_DIR = os.getenv("DOCS_DIR", str(Path(__file__).resolve().parent / "evals" / "docs"))
MENTION = re.compile(r"<@[A-Z0-9]+>\s*")


def held_blocks(qid: str, question: str, answer: str, sources: list[str]) -> list[dict]:
    return [
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*Q:* {question}\n*Draft answer (held for approval):*\n{answer}"}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": "Sources: " + (", ".join(sources) or "none")}]},
        {"type": "actions", "block_id": "approval", "elements": [
            {"type": "button", "action_id": "approve_answer", "style": "primary", "value": qid,
             "text": {"type": "plain_text", "text": "Approve"}},
            {"type": "button", "action_id": "reject_answer", "style": "danger", "value": qid,
             "text": {"type": "plain_text", "text": "Reject"}},
        ]},
    ]


def create_app(model=None, docs_dir: str = DOCS_DIR, approvers: set[str] | None = None, **app_kwargs) -> App:
    app_kwargs.setdefault("token", os.getenv("SLACK_BOT_TOKEN"))
    app_kwargs.setdefault("signing_secret", os.getenv("SLACK_SIGNING_SECRET"))
    app = App(process_before_response=True, **app_kwargs)
    model = model or model_from_env()
    docs = Docs(docs_dir)
    if approvers is None:
        approvers = {a.strip() for a in os.getenv("SLACK_APPROVERS", "").split(",") if a.strip()}
    pending: dict[str, dict] = {}
    app._pending = pending  # exposed for tests

    @app.event("app_mention")
    def on_mention(event, say):
        question = MENTION.sub("", event.get("text", "")).strip()
        if not question:
            say(text="Ask me a question about the kits.", thread_ts=event.get("ts"))
            return
        r = run_agent(question, docs, model)
        if r.outcome != "answered":
            say(text=f"Not answering: {r.answer or r.stopped_reason}", thread_ts=event.get("ts"))
            return
        qid = uuid.uuid4().hex[:12]
        pending[qid] = {"question": question, "answer": r.answer, "sources": r.sources}
        say(text="Draft answer held for approval", blocks=held_blocks(qid, question, r.answer, r.sources),
            thread_ts=event.get("ts"))

    def _decide(ack, body, client, approved: bool):
        ack()
        user = body["user"]["id"]
        channel = body["channel"]["id"]
        qid = body["actions"][0]["value"]
        if approvers and user not in approvers:
            client.chat_postEphemeral(channel=channel, user=user, text="You are not on the approver list.")
            return
        item = pending.pop(qid, None)
        if item is None:
            client.chat_postEphemeral(channel=channel, user=user, text="Already decided or expired.")
            return
        if approved:
            text = f"*Q:* {item['question']}\n{item['answer']}"
            footer = f"Approved by <@{user}> · sources: {', '.join(item['sources'])}"
        else:
            text = f"*Q:* {item['question']}\n_Answer rejected._"
            footer = f"Rejected by <@{user}>"
        client.chat_update(channel=channel, ts=body["message"]["ts"], text=text, blocks=[
            {"type": "section", "text": {"type": "mrkdwn", "text": text}},
            {"type": "context", "elements": [{"type": "mrkdwn", "text": footer}]},
        ])

    @app.action("approve_answer")
    def approve(ack, body, client):
        _decide(ack, body, client, True)

    @app.action("reject_answer")
    def reject(ack, body, client):
        _decide(ack, body, client, False)

    return app


if __name__ == "__main__":
    bolt = create_app()
    if os.getenv("SLACK_APP_TOKEN"):
        from slack_bolt.adapter.socket_mode import SocketModeHandler

        SocketModeHandler(bolt, os.environ["SLACK_APP_TOKEN"]).start()
    else:
        bolt.start(port=int(os.getenv("PORT", "3000")))
