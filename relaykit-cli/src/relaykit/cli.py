"""relaykit: small CLI for the webhook relays in automation-starter-kits.

  relaykit sign  [--secret-env RELAY_HMAC_SECRET] (--data JSON | --file PATH)
  relaykit verify --signature sha256=... [--secret-env VAR] (--data JSON | --file PATH)
  relaykit send  URL (--data JSON | --file PATH) [--idempotency-key K] [--sign] [--retries 4] [--token-env RELAY_TOKEN]
  relaykit stats LOG.jsonl [--json]

Secrets are read from environment variables, never from arguments, so they do not land in shell history.
Exit codes: 0 ok, 1 failure (bad signature, request failed), 2 usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import http.client
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

from . import __version__


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify(secret: str, body: bytes, header: str) -> bool:
    # Compare bytes: compare_digest raises TypeError for str arguments with non-ASCII characters.
    return hmac.compare_digest(sign(secret, body).encode(), header.strip().encode(errors="surrogateescape"))


def _body(a) -> bytes:
    if a.file:
        with open(a.file, "rb") as f:
            return f.read()
    return (a.data or "{}").encode()


def _secret(name: str) -> str:
    v = os.getenv(name, "")
    if not v:
        print(f"relaykit: environment variable {name} is not set", file=sys.stderr)
        raise SystemExit(2)
    return v


def backoff(attempt: int, base: float = 0.2, cap: float = 5.0) -> float:
    """Upper bound of the wait after a failed attempt (1-based), capped exponential."""
    return min(cap, base * (2 ** (attempt - 1)))


def send(url: str, body: bytes, headers: dict, retries: int, sleep=time.sleep, opener=urllib.request.urlopen):
    """POST with retries on network errors, 429 and 5xx. Returns (status, body, attempts)."""
    last = (0, b"", 0)
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json", **headers})
        try:
            with opener(req, timeout=10) as r:
                return r.status, r.read(), attempt
        except urllib.error.HTTPError as e:
            last = (e.code, e.read(), attempt)
            if e.code != 429 and e.code < 500:
                return last
        except (OSError, http.client.HTTPException) as e:  # URLError and timeouts are OSErrors
            last = (0, str(e).encode(), attempt)
        if attempt < retries:
            sleep(random.uniform(0, backoff(attempt)))
    return last


def stats(path: str) -> dict:
    s = {"rows": 0, "ok": 0, "failed": 0, "unparseable": 0, "retried": 0, "idempotency_keys": 0, "top_errors": {}}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError
            except ValueError:
                s["unparseable"] += 1
                continue
            s["rows"] += 1
            if row.get("ok"):
                s["ok"] += 1
            else:
                s["failed"] += 1
                err = str(row.get("error", "unknown"))[:80]
                s["top_errors"][err] = s["top_errors"].get(err, 0) + 1
            if isinstance(row.get("attempts"), int) and row["attempts"] > 1:
                s["retried"] += 1
            if row.get("idempotency_key"):
                s["idempotency_keys"] += 1
    s["top_errors"] = dict(sorted(s["top_errors"].items(), key=lambda kv: -kv[1])[:5])
    return s


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="relaykit", description="Tools for the webhook relays.")
    p.add_argument("--version", action="version", version=f"relaykit {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def body_args(sp):
        g = sp.add_mutually_exclusive_group(required=True)
        g.add_argument("--data")
        g.add_argument("--file")

    sp = sub.add_parser("sign", help="print the X-Relay-Signature value for a body")
    body_args(sp)
    sp.add_argument("--secret-env", default="RELAY_HMAC_SECRET")

    sp = sub.add_parser("verify", help="check a signature (exit 1 if it does not match)")
    body_args(sp)
    sp.add_argument("--signature", required=True)
    sp.add_argument("--secret-env", default="RELAY_HMAC_SECRET")

    sp = sub.add_parser("send", help="POST a body to a relay with retries")
    sp.add_argument("url")
    body_args(sp)
    sp.add_argument("--idempotency-key")
    sp.add_argument("--sign", action="store_true", help="add X-Relay-Signature using --secret-env")
    sp.add_argument("--secret-env", default="RELAY_HMAC_SECRET")
    sp.add_argument("--token-env", help="env var holding a bearer token")
    sp.add_argument("--retries", type=int, default=4)

    sp = sub.add_parser("stats", help="summarize a relay JSON-lines log")
    sp.add_argument("log")
    sp.add_argument("--json", action="store_true")
    return p


def main(argv=None) -> int:
    try:
        return _run(build_parser().parse_args(argv))
    except (OSError, ValueError) as e:  # unreadable --file or log, malformed URL
        print(f"relaykit: {e}", file=sys.stderr)
        return 2


def _run(a) -> int:
    if a.cmd == "sign":
        print(sign(_secret(a.secret_env), _body(a)))
        return 0
    if a.cmd == "verify":
        ok = verify(_secret(a.secret_env), _body(a), a.signature)
        print("valid" if ok else "INVALID")
        return 0 if ok else 1
    if a.cmd == "send":
        if a.retries < 1:
            print("relaykit: --retries must be >= 1", file=sys.stderr)
            return 2
        body = _body(a)
        headers = {}
        if a.idempotency_key:
            headers["Idempotency-Key"] = a.idempotency_key
        if a.sign:
            headers["X-Relay-Signature"] = sign(_secret(a.secret_env), body)
        if a.token_env:
            headers["Authorization"] = "Bearer " + _secret(a.token_env)
        status, resp, attempts = send(a.url, body, headers, a.retries)
        print(json.dumps({"status": status, "attempts": attempts, "body": resp.decode(errors="replace")[:500]}))
        return 0 if 200 <= status < 300 else 1
    if a.cmd == "stats":
        s = stats(a.log)
        if a.json:
            print(json.dumps(s, indent=2))
        else:
            print(f"{s['rows']} rows: {s['ok']} ok, {s['failed']} failed, {s['retried']} retried, "
                  f"{s['idempotency_keys']} with idempotency keys, {s['unparseable']} unparseable")
            for err, n in s["top_errors"].items():
                print(f"  {n:>6}  {err}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
