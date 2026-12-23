import json
import os
import socket
import subprocess
import sys
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from relaykit import cli

GO_RELAY_SIG = "sha256=" + __import__("hmac").new(b"s3cret", b'{"text":"hi"}', __import__("hashlib").sha256).hexdigest()


def test_sign_and_verify_roundtrip(monkeypatch, capsys):
    monkeypatch.setenv("RELAY_HMAC_SECRET", "s3cret")
    assert cli.main(["sign", "--data", '{"text":"hi"}']) == 0
    sig = capsys.readouterr().out.strip()
    assert sig == GO_RELAY_SIG
    assert cli.main(["verify", "--data", '{"text":"hi"}', "--signature", sig]) == 0
    assert cli.main(["verify", "--data", '{"text":"hi!"}', "--signature", sig]) == 1


def test_missing_secret_env_is_an_error(monkeypatch):
    monkeypatch.delenv("RELAY_HMAC_SECRET", raising=False)
    with pytest.raises(SystemExit) as e:
        cli.main(["sign", "--data", "{}"])
    assert e.value.code == 2


def test_verify_rejects_a_non_ascii_signature(monkeypatch):
    monkeypatch.setenv("RELAY_HMAC_SECRET", "s3cret")
    assert cli.main(["verify", "--data", "{}", "--signature", "sha256=é"]) == 1


def test_usage_errors_exit_2_without_a_traceback(tmp_path, capsys):
    missing = str(tmp_path / "missing.json")
    assert cli.main(["stats", missing]) == 2
    assert cli.main(["send", "http://127.0.0.1:9/", "--file", missing]) == 2
    assert cli.main(["send", "not-a-url", "--data", "{}"]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_send_retries_a_truncated_response():
    import http.client
    calls = []

    def opener(req, timeout):
        calls.append(1)
        raise http.client.IncompleteRead(b"")

    status, _, attempts = cli.send("http://127.0.0.1/", b"{}", {}, retries=3, sleep=lambda s: None, opener=opener)
    assert (status, attempts, len(calls)) == (0, 3, 3)


def test_backoff_caps():
    assert [cli.backoff(n) for n in (1, 2, 3, 10)] == [0.2, 0.4, 0.8, 5.0]


class Flaky:
    def __init__(self, codes):
        self.codes, self.hits, self.headers = list(codes), 0, []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                outer.hits += 1
                outer.headers.append(dict(self.headers))
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                code = outer.codes.pop(0) if outer.codes else 200
                b = json.dumps({"ok": code == 200}).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/"


def test_send_retries_5xx_then_succeeds():
    f = Flaky([503, 500])
    status, _, attempts = cli.send(f.url, b"{}", {"Idempotency-Key": "k1"}, retries=4, sleep=lambda s: None)
    assert (status, attempts, f.hits) == (200, 3, 3)
    assert all(h.get("Idempotency-Key") == "k1" for h in f.headers)


def test_send_does_not_retry_4xx():
    f = Flaky([401])
    status, _, attempts = cli.send(f.url, b"{}", {}, retries=4, sleep=lambda s: None)
    assert (status, attempts, f.hits) == (401, 1, 1)


def test_send_gives_up_on_unreachable_host():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    status, _, attempts = cli.send(f"http://127.0.0.1:{port}/", b"{}", {}, retries=2, sleep=lambda s: None)
    assert status == 0 and attempts == 2


def test_stats(tmp_path, capsys):
    log = tmp_path / "runs.jsonl"
    log.write_text('{"ok":true,"idempotency_key":"a"}\n{"ok":false,"error":"downstream status 503","attempts":4}\n'
                   '{"ok":false,"error":"downstream status 503"}\nbroken\n[1]\n')
    assert cli.main(["stats", str(log), "--json"]) == 0
    s = json.loads(capsys.readouterr().out)
    assert (s["rows"], s["ok"], s["failed"], s["retried"], s["unparseable"]) == (3, 1, 2, 1, 2)
    assert s["top_errors"] == {"downstream status 503": 2}


def test_send_against_real_python_relay(tmp_path):
    root = Path(__file__).resolve().parents[2]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, str(root / "webhook-relay" / "glue.py")],
                         env={**os.environ, "PORT": str(port), "OUT_SHEET": str(tmp_path / "o.jsonl")},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        status, body, attempts = cli.send(f"http://127.0.0.1:{port}/", b'{"text":"cli"}', {}, retries=20,
                                          sleep=lambda s: __import__("time").sleep(0.1))
        assert status == 200 and json.loads(body)["echo"] == "cli"
    finally:
        p.terminate(); p.wait(5)
