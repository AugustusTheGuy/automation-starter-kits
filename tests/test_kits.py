"""Offline smoke tests for the starter kits. Run: python -m unittest discover -s tests -v"""
import asyncio, http.client, importlib.util, json, logging, os, py_compile, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KITS = ["web-scraper", "webhook-relay", "llm-agent-guarded", "solana-wallet-alerts", "solana-paper-watcher", "solana-paper-dashboard", "livekit-command-bridge"]


def load(kit, mod):
    spec = importlib.util.spec_from_file_location(f"{kit}_{mod}".replace("-", "_"), os.path.join(ROOT, kit, mod + ".py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m  # dataclasses look their module up here
    spec.loader.exec_module(m)
    return m


def has(*mods):
    return all(importlib.util.find_spec(m) for m in mods)


class Compile(unittest.TestCase):
    def test_all_kits_compile(self):
        for kit in KITS:
            for f in os.listdir(os.path.join(ROOT, kit)):
                if f.endswith(".py"):
                    py_compile.compile(os.path.join(ROOT, kit, f), doraise=True)


class WebhookRelay(unittest.TestCase):
    def test_health_post_and_bad_json(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
        d = tempfile.mkdtemp(); out = os.path.join(d, "runs.jsonl")
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "webhook-relay", "glue.py")],
                             env={**os.environ, "PORT": str(port), "OUT_SHEET": out}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            base = f"http://127.0.0.1:{port}"
            for _ in range(50):
                try: urllib.request.urlopen(base + "/health", timeout=1); break
                except OSError: time.sleep(0.1)
            self.assertEqual(json.load(urllib.request.urlopen(base + "/health")), {"ok": True})
            req = urllib.request.Request(base + "/", data=json.dumps({"text": "hi"}).encode(), headers={"Content-Type": "application/json"})
            self.assertEqual(json.load(urllib.request.urlopen(req))["echo"], "hi")
            bad = urllib.request.Request(base + "/", data=b"not json")
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(bad)
            self.assertEqual(e.exception.code, 400)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(json.loads(f.readline())["echo"], "hi")
            for body in (b"\xff\xfe", b"[" * 200_000, b"[1]"):  # not UTF-8, nested too deep, not an object
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(base + "/", data=body))
                self.assertEqual(e.exception.code, 400)
            # Headers only: the relay answers before the body, so sending one would race with its close.
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.putrequest("POST", "/"); c.putheader("Transfer-Encoding", "chunked"); c.endheaders()
            self.assertEqual(c.getresponse().status, 411); c.close()
        finally:
            p.terminate(); p.wait(5)


@unittest.skipUnless(has("httpx", "bs4", "pydantic", "tenacity"), "scraper deps not installed")
class Scraper(unittest.TestCase):
    def test_block_detection(self):
        m = load("web-scraper", "scraper")
        self.assertTrue(m.blocked(403, ""))
        self.assertTrue(m.blocked(200, "<title>Just a moment...</title>"))
        self.assertFalse(m.blocked(200, "<html><title>ok</title></html>"))

    def test_http_error_page_is_not_scraped_as_data(self):
        m = load("web-scraper", "scraper")

        async def run(status):
            s = m.Scraper(m.ScrapeConfig(start_url="http://x/", fields=[{"name": "title", "selector": "title"}]))
            async def fetch(url): return status, "<title>page</title>"
            s.fetch = fetch
            try: return await s.run()
            finally: await s.close()

        self.assertEqual(asyncio.run(run(200)), ([{"title": "page"}], []))
        self.assertEqual(asyncio.run(run(500)), ([], ["http_500:http://x/"]))


@unittest.skipUnless(has("httpx"), "httpx not installed")
class Solana(unittest.TestCase):
    def test_pubkey_validation(self):
        m = load("solana-paper-dashboard", "agent_gui")
        self.assertTrue(m.valid_pubkey("11111111111111111111111111111111"))  # System Program id
        self.assertFalse(m.valid_pubkey("not-a-key"))
        self.assertFalse(m.valid_pubkey("0OIl" * 10))

    def test_errors_and_logs_do_not_reveal_urls(self):
        import httpx
        for kit, mod in (("solana-wallet-alerts", "alert"), ("solana-paper-watcher", "agent")):
            with tempfile.TemporaryDirectory() as d:
                cwd = os.getcwd(); os.chdir(d)  # agent.py opens agent.log in the working directory
                try: m = load(kit, mod)
                finally: os.chdir(cwd)
                for h in [h for h in logging.getLogger().handlers if isinstance(h, logging.FileHandler)]:
                    logging.getLogger().removeHandler(h); h.close()
            req = httpx.Request("POST", "https://rpc.example/?api-key=s3cret")
            err = httpx.HTTPStatusError(f"429 for url {req.url}", request=req, response=httpx.Response(429, request=req))
            self.assertEqual(m.describe(err), "HTTP 429")
            self.assertNotIn("s3cret", m.describe(httpx.ConnectError("https://rpc.example/?api-key=s3cret", request=req)))
            self.assertFalse(logging.getLogger("httpx").isEnabledFor(logging.INFO))

    def test_failed_telegram_alert_is_retried(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd(); os.chdir(d)
            try:
                m = load("solana-paper-watcher", "agent")
                m.DRY, m.PAPER, m.TG_CHAT = False, False, "chat"

                async def go():
                    a = m.WorkingAgent()
                    class Bot:
                        up = False
                        async def send_message(self, **kw):
                            if not self.up: raise RuntimeError("down")
                    a.bot = Bot()
                    alert = m.Alert(addr="A" * 32, sig="sig", slot=1)
                    await a.emit([alert]); first = dict(a.seen)
                    a.bot.up = True
                    await a.emit([alert]); await a.close()
                    return first, a.seen
                first, second = asyncio.run(go())
            finally:
                os.chdir(cwd)
                for h in [h for h in logging.getLogger().handlers if isinstance(h, logging.FileHandler)]:
                    logging.getLogger().removeHandler(h); h.close()
        self.assertEqual(first, {})
        self.assertEqual(list(second), ["A" * 32 + "|sig"])

    def test_dashboard_refuses_other_origins(self):
        m = load("solana-paper-dashboard", "agent_gui")
        srv = m.LocalServer(("127.0.0.1", 0), m.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"

        def status(path, data=None, **headers):
            try: return urllib.request.urlopen(urllib.request.Request(base + path, data=data, headers=headers)).status
            except urllib.error.HTTPError as e: return e.code
        try:
            self.assertEqual(status("/api/state"), 200)
            self.assertEqual(status("/api/state", Host="evil.example"), 403)
            self.assertEqual(status("/api/toggle", b"{}", Origin="https://evil.example"), 403)
            self.assertFalse(m.state["running"])
            self.assertEqual(status("/api/watch", b'{"addr": 5}', Origin=base), 400)
        finally:
            srv.shutdown(); srv.server_close()

    def test_watcher_refuses_live(self):
        env = {**os.environ, "LIVE": "1", "WATCH_ADDRESSES": "11111111111111111111111111111111"}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "solana-paper-watcher", "agent.py")], env=env,
                           capture_output=True, text=True, timeout=20, cwd=tempfile.mkdtemp())
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
