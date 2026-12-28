"""Local Chromium regression workflows. No outside traffic or accounts."""

import json
import os
import shutil
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from test_agent_browser import PrivateHome

from showflow import (
    AgentBrowser,
    BrowserAdapter,
    BrowserWorker,
    ShowflowSafetyError,
    benchmark_browser,
    browser_cli,
    profiles,
)
from showflow.browser_login import LoginGate, navigate
from showflow.browser_tools import scene_options


class Limits(unittest.TestCase):
    def test_operator_scope(self):
        gate = LoginGate(
            "https://app.test",
            {"https://app.test/home"},
            "https://app.test/login",
            "https://id.test/login",
            "https://app.test/callback",
        )
        for url in (
            "https://wrong.test/login",
            "https://app.test/pay",
            "https://id.test/login?scope=payments",
            "https://app.test/callback?next=/checkout",
            "https://id.test/login?redirect_uri=https://evil.test",
        ):
            with self.subTest(url=url), self.assertRaises(ShowflowSafetyError):
                gate.destination(url)

    def test_guards(self):
        for request in (
            {"action": "click", "target": "Buy now"},
            {"action": "click", "target": "Show", "force": True},
            {"action": "snapshot", "delta": "yes"},
            {"action": "evaluate", "code": "x"},
            {"action": "fill", "target": "card"},
            {"action": "open", "url": "about:blank"},
        ):
            with self.assertRaises(ShowflowSafetyError):
                BrowserAdapter(None).dispatch(request)
        self.assertGreater(
            scene_options("teaching", "one two three four five", "")["hold"],
            scene_options("fast", "one two three four five", "")["hold"],
        )
        self.assertEqual(scene_options("human", "", "One two")["sync"], "settled")


class Pages(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def redirect(self, url, cookie=None):
        self.send_response(302)
        if cookie:
            self.send_header("Set-Cookie", cookie + "; Path=/; HttpOnly")
        self.send_header("Location", url)
        self.end_headers()

    def do_POST(self):
        self.server.hits.append(self.path)
        if self.path == "/login":
            self.redirect(self.server.base + "/callback?code=test&state=test", "provider=private")
        else:
            self.send_error(405)

    def do_GET(self):
        self.server.hits.append(self.path)
        if self.path == "/login":
            self.redirect(self.server.provider + "/login?state=test")
            return
        if self.path.startswith("/callback?"):
            self.redirect(self.server.base + "/home", "app=ok")
            return
        body = """<h1>Start</h1><button onclick="this.hidden=true;document.querySelector('p').hidden=false">Show details</button>
        <p hidden>Ready</p><a href="/docs">Docs</a>"""
        if self.path.startswith("/login?"):
            body = '<form method=post action="/login"><button>Sign in</button></form>'
        if self.path == "/home":
            body = (
                "<h1>Workspace</h1>"
                if "app=ok" in self.headers.get("Cookie", "")
                else "<input type=password>"
            )
        if self.path == "/docs":
            body = "<h1>Documentation</h1>"
        if self.path == "/late":
            body = """<h1>Welcome</h1><script>setTimeout(()=>{let a=document.createElement('a');
            a.href='/docs';a.innerText='Docs';document.body.append(a)},300)</script>"""
        if self.path == "/graphic":
            body = """<button onclick="this.hidden=true;document.querySelector('p').hidden=false"
            style="padding:0;border:0"><canvas width=350 height=90></canvas></button><p hidden>Ready</p>
            <script>const c=document.querySelector('canvas').getContext('2d');
            c.fillStyle='white';c.fillRect(0,0,350,90);c.font='40px Arial';c.fillStyle='black';
            c.fillText('Show details',40,59)</script>"""
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body.encode())


@unittest.skipUnless(os.getenv("SHOWFLOW_TEST_BROWSER") == "1", "Requires Chromium")
class Jobs(PrivateHome):
    def setUp(self):
        super().setUp()
        server = ThreadingHTTPServer(("127.0.0.1", 0), Pages)
        self.url = server.base = f"http://127.0.0.1:{server.server_port}"
        self.provider = server.provider = f"http://localhost:{server.server_port}"
        self.hits = server.hits = []
        self.pages = [self.url, self.url + "/docs", self.url + "/late", self.url + "/graphic"]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_ref_and_dialog_recovery(self):
        with AgentBrowser() as b:
            items = b.open(self.url)["items"]
            ref = next(i["ref"] for i in items if i["name"] == "Show details")
            b._page.evaluate("""()=>{const d=document.createElement('dialog');d.innerText='Loading';
                document.body.append(d);d.showModal();setTimeout(()=>d.remove(),120);
                document.body.prepend(document.createElement('button'))}""")
            b.click(ref, expect="Ready")
            self.assertGreater(b._retries, 0)
            b.open(self.url)
            ref = next(i["ref"] for i in b.snapshot()["items"] if i["name"] == "Show details")
            b._page.evaluate(
                """()=>{const e=document.querySelector('button'); e.replaceWith(e.cloneNode(true))}"""
            )
            with self.assertRaises(ValueError):
                b.click(ref, expect="Ready")

    def test_worker_delta_recovery(self):
        with BrowserWorker() as worker:
            with worker.session(pages=self.pages, retries=4) as b:
                initial = b.open(self.url)
                self.assertEqual(b.snapshot(delta=True)["items"], [])
                change = b.click("Show details", expect="Ready", delta=True)
                self.assertEqual(
                    change["removed"],
                    [next(i["ref"] for i in initial["items"] if i["name"] == "Show details")],
                )
                b._page.evaluate("document.cookie='test=alpha';localStorage.x='test'")
                with self.assertRaises(RuntimeError), worker.session():
                    pass
            with worker.session(pages=self.pages, retries=4) as b:
                b.open(self.url + "/late")
                self.assertTrue(b._page.evaluate("!document.cookie && !localStorage.x"))
                b.click("Docs")
                self.assertTrue(b.expect_visible("Documentation"))
                self.assertEqual(self.hits.count("/docs"), 1)

    def test_cache_and_external_recording(self):
        with AgentBrowser(pages=self.pages) as b:
            b.open(self.url)
            plan = [
                {
                    "action": "click",
                    "target": "Docs",
                    "caption": "Read the documentation",
                    "narration": "Here is the documentation.",
                }
            ]
            b.rehearse(plan, cache="tour")
            b.open(self.url)
            with b.recording(self.home / "take", captions=True, fps=30):
                b.replay("tour")
            self.assertIn(
                "Here is the documentation",
                (self.home / "take.project" / "narration.json").read_text(),
            )
            b.open(self.url)
            b._page.evaluate("document.querySelector('a').href='/late'")
            with self.assertRaises(ValueError):
                b.replay("tour")
            self.assertNotIn("/late", self.hits)
            b.open(self.url)
            steps = iter([*plan, {"action": "finish"}])
            with b.recording(self.home / "external", fps=30):
                self.assertEqual(BrowserAdapter(b).run(lambda result: next(steps)), 1)
            self.assertTrue((self.home / "external.project" / "project.json").exists())

    @unittest.skipUnless(shutil.which("tesseract"), "Local OCR")
    def test_visual(self):
        with AgentBrowser(visual=True) as b:
            b.open(self.url + "/graphic")
            with self.assertRaises(ShowflowSafetyError):
                b.visual_target("Buy")
            ref = b.visual_target("Show details")
            b.click(ref, expect="Ready")

    def test_supervised_redirects(self):
        from playwright.sync_api import BrowserType

        launch = BrowserType.launch

        def headless(engine, **kwargs):
            kwargs["headless"] = True
            return launch(engine, **kwargs)

        def operator(page, gate):
            for _ in range(5):
                if gate.pending:
                    url, gate.pending = gate.pending, None
                    navigate(page, gate, url)
                elif page.url.startswith(self.provider):
                    page.locator("button").click()
                else:
                    break
            self.assertFalse(gate.blocked)

        opts = SimpleNamespace(
            url=self.url + "/login",
            name="team",
            marker="Workspace",
            allow=[],
            check=self.url + "/home",
            identity_url=self.provider + "/login",
            callback=self.url + "/callback",
        )
        profiles.create("team")
        with (
            patch.object(BrowserType, "launch", headless),
            patch.object(browser_cli, "wait_for_operator", operator),
            patch("sys.stdin.isatty", return_value=True),
            patch("sys.stdout.isatty", return_value=True),
        ):
            browser_cli._login(opts)
        with profiles.session("team") as data:
            self.assertNotIn("provider", json.dumps(data))
            self.assertNotIn("code=test", json.dumps(data))
        with AgentBrowser(profile="team") as b:
            self.assertEqual(b.preflight([self.url])[self.url], "authenticated")

    def test_metrics(self):
        result = benchmark_browser(
            self.url, [{"action": "click", "target": "Docs"}], pages=self.pages, runs=2
        )
        self.assertEqual(result["successful"], 2)
        self.assertGreater(result["action_p95_ms"], 0)
        self.assertGreater(result["runs"][0]["estimated_tokens"], 0)
        self.assertNotIn(self.url, json.dumps(result))
