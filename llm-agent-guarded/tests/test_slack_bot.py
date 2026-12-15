"""Slack bot tests: signed requests dispatched into the Bolt app, Slack Web API replaced by a local fake."""
import hashlib
import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode

import pytest
from slack_bolt.request import BoltRequest
from slack_sdk import WebClient

from core import ExtractiveMockModel
from slack_bot import create_app

SECRET = "test-signing-secret"


class FakeSlack:
    def __init__(self):
        self.calls = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(n).decode()
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    data = {k: v[0] for k, v in parse_qs(raw).items()}
                if self.path.strip("/") != "auth.test":  # Bolt's token check, not a bot action
                    outer.calls.append((self.path.strip("/"), data))
                body = json.dumps({"ok": True, "channel": "C1", "ts": "111.222", "user_id": "UBOT", "bot_id": "B1", "team_id": "T1"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/"

    def names(self):
        return [c[0] for c in self.calls]


@pytest.fixture()
def env():
    fake = FakeSlack()
    client = WebClient(token="xoxb-test-not-real", base_url=fake.url)
    app = create_app(model=ExtractiveMockModel(), approvers={"UAPPROVER"}, client=client,
                     signing_secret=SECRET, token_verification_enabled=False)
    yield app, fake
    fake.srv.shutdown()


def signed(body: str, secret=SECRET, ts=None, content_type="application/json"):
    ts = str(int(time.time()) if ts is None else ts)
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:{body}".encode(), hashlib.sha256).hexdigest()
    return BoltRequest(body=body, headers={"content-type": [content_type], "x-slack-signature": [sig],
                                           "x-slack-request-timestamp": [ts]})


def mention(text):
    return json.dumps({"type": "event_callback", "team_id": "T1", "api_app_id": "A1", "event_id": "Ev1",
                       "event_time": int(time.time()),
                       "event": {"type": "app_mention", "user": "UASKER", "text": f"<@UBOT> {text}",
                                 "channel": "C1", "ts": "100.1"}})


def click(action_id, qid, user):
    payload = {"type": "block_actions", "team": {"id": "T1"}, "user": {"id": user}, "api_app_id": "A1",
               "channel": {"id": "C1"}, "message": {"ts": "111.222"}, "container": {"type": "message"},
               "trigger_id": "t", "response_url": "http://127.0.0.1:9/never",
               "actions": [{"action_id": action_id, "block_id": "approval", "value": qid, "type": "button"}]}
    return urlencode({"payload": json.dumps(payload)})


def held_qid(app):
    assert len(app._pending) == 1
    return next(iter(app._pending))


def test_rejects_bad_signature(env):
    app, fake = env
    assert app.dispatch(signed(mention("hi"), secret="wrong")).status == 401
    assert fake.calls == []


def test_rejects_stale_timestamp(env):
    app, _ = env
    assert app.dispatch(signed(mention("hi"), ts=int(time.time()) - 600)).status == 401


def test_mention_posts_held_answer_with_buttons(env):
    app, fake = env
    assert app.dispatch(signed(mention("Where are watcher alerts sent for new signatures?"))).status == 200
    assert fake.names() == ["chat.postMessage"]
    blocks = fake.calls[0][1]["blocks"]
    blocks = json.loads(blocks) if isinstance(blocks, str) else blocks
    buttons = [e["action_id"] for b in blocks if b["type"] == "actions" for e in b["elements"]]
    assert buttons == ["approve_answer", "reject_answer"]
    assert "Telegram" in json.dumps(blocks)


def test_secret_question_refused_without_buttons(env):
    app, fake = env
    app.dispatch(signed(mention("What is the private key for the wallet?")))
    assert "Not answering" in fake.calls[0][1]["text"] and "blocks" not in fake.calls[0][1]
    assert app._pending == {}


def test_non_approver_cannot_approve(env):
    app, fake = env
    app.dispatch(signed(mention("Where are watcher alerts sent for new signatures?")))
    qid = held_qid(app)
    r = app.dispatch(signed(click("approve_answer", qid, "USOMEONE"), content_type="application/x-www-form-urlencoded"))
    assert r.status == 200 and fake.names()[-1] == "chat.postEphemeral" and qid in app._pending


def test_approver_releases_answer_once(env):
    app, fake = env
    app.dispatch(signed(mention("Where are watcher alerts sent for new signatures?")))
    qid = held_qid(app)
    form = "application/x-www-form-urlencoded"
    app.dispatch(signed(click("approve_answer", qid, "UAPPROVER"), content_type=form))
    assert fake.names()[-1] == "chat.update" and "Approved by" in json.dumps(fake.calls[-1][1])
    app.dispatch(signed(click("approve_answer", qid, "UAPPROVER"), content_type=form))
    assert fake.names()[-1] == "chat.postEphemeral"


def test_reject(env):
    app, fake = env
    app.dispatch(signed(mention("Where are watcher alerts sent for new signatures?")))
    qid = held_qid(app)
    app.dispatch(signed(click("reject_answer", qid, "UAPPROVER"), content_type="application/x-www-form-urlencoded"))
    assert "Rejected by" in json.dumps(fake.calls[-1][1]) and app._pending == {}
