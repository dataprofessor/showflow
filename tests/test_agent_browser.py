"""Only local test fixtures. No live accounts or real keychain entries."""

import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from showflow import (
    AgentBrowser,
    AuthenticationRequired,
    ProfileError,
    Project,
    ShowflowSafetyError,
    browser_cli,
    profiles,
)
from showflow.browser_safety import address, review_text


class Store:
    def __init__(self):
        self.keys = {}

    def get_password(self, service, name):
        return self.keys.get((service, name))

    def set_password(self, service, name, value):
        self.keys[service, name] = value

    def delete_password(self, service, name):
        del self.keys[service, name]


class PrivateHome(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.store = Store()
        for p in (
            patch.object(Path, "home", return_value=self.home),
            patch.object(profiles, "_keychain", return_value=self.store),
        ):
            p.start()
            self.addCleanup(p.stop)


class Policy(PrivateHome):
    def test_storage(self):
        profiles.create("work")
        with profiles.session("work") as state:
            state["private"] = "session-test-secret"
            with self.assertRaises(ProfileError):
                profiles.delete("work")
        path = profiles._root() / "work.state"
        self.assertNotIn(b"session-test-secret", path.read_bytes())
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with profiles.session("work") as state:
            self.assertEqual(state["private"], "session-test-secret")
        path.write_bytes(path.read_bytes()[3:])
        with self.assertRaises(ProfileError), profiles.session("work"):
            pass
        profiles.delete("work")
        self.assertFalse(self.store.keys or profiles.names())

    def test_no_fallback(self):
        with self.assertRaises(ValueError):
            profiles.create("../admin")
        with (
            patch.object(profiles, "_keychain", side_effect=RuntimeError),
            self.assertRaises(ProfileError),
        ):
            profiles.create("work")
        self.assertEqual(profiles.names(), [])

    def test_action_policy(self):
        for value in [
            "Buy now",
            "Pay",
            "Transfer funds",
            "checkout",
            "Start trial",
            "addCard",
            "Purchase credits",
            "Renew",
            "Subscribe",
            "Generate",
            "Confirm",
            "Delete",
            "Invite",
            "Trade",
            "Publish",
            "Send message",
            "Show billing",
            "Continue",
            "Ｕｐｇｒａｄｅ",
        ]:
            with self.subTest(value=value), self.assertRaises(ShowflowSafetyError):
                review_text(value, action=True)
        for url in [
            "http://example.org",
            "https://example.org/%70ay",
            "https://bank.test",
            "https://a.test/payments",
            "https://x.test/docs?buy",
            "file:///etc",
            "https://user@x.test",
            "https://x.test/../pay",
            "https://a.test/add-card",
        ]:
            with self.subTest(url=url), self.assertRaises(ShowflowSafetyError):
                address(url)
        self.assertEqual(address("https://example.org/pricing")[1], "https://example.org/pricing")
        for op in ["fill", "evaluate", "submit", "download", "press", "override"]:
            with self.assertRaises(ShowflowSafetyError):
                browser_cli._request(None, {"action": op})


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.server.hits.append(self.path)
        self.send_response(200)
        if self.path == "/login":
            self.send_header("Set-Cookie", "sid=private-test-cookie; HttpOnly; Path=/")
        self.end_headers()

    def do_GET(self):
        self.server.hits.append(self.path)
        if self.path == "/bounce":
            self.send_response(302)
            self.send_header("Location", "/checkout")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        body = """<main><h1>Home</h1><a href="/docs">Docs</a>
        <div><button onclick="document.querySelector('p').hidden=false">Show details</button>
        <p hidden>Ready</p></div><button>Buy now</button>
        <button onclick="act()">Show report</button>
        <script>function act(){fetch('/charge',{method:'POST'});document.querySelector('p').hidden=false}</script>
        </main>"""
        if self.path == "/ambiguous":
            body = "<dialog open>Monthly subscription <button>Show options</button></dialog>"
        if self.path == "/indirect":
            body = """<button onclick="act()">Show details</button><p hidden>Ready</p>
            <script>function act(){fetch('/docs',{headers:{'X-HTTP-Method-Override':'DELETE'}});
            document.querySelector('p').hidden=false}</script>"""
        if self.path == "/private":
            body = (
                "<h1>Workspace</h1>"
                if "sid=private-test-cookie" in self.headers.get("Cookie", "")
                else "<input type=password>"
            )
        if self.path == "/login":
            body = "<form method=post><button>Login</button></form>"
        if self.path == "/docs":
            body = "<h1>Documentation</h1>"
        self.wfile.write(body.encode())


@unittest.skipUnless(os.environ.get("SHOWFLOW_TEST_BROWSER") == "1", "Requires local Chromium")
class Live(PrivateHome):
    def setUp(self):
        super().setUp()
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:" + str(server.server_port)
        self.hits = server.hits = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_click_and_record(self):
        with AgentBrowser(pages=[self.url, self.url + "/docs"]) as b:
            first = b.open(self.url)
            ref = next(i["ref"] for i in first["items"] if i["name"] == "Show details")
            with b.recording(self.home / "demo", fps=30, captions=True):
                b.click(ref, expect="Ready", caption="Read the details")
                b.click("Docs")
                b.expect_visible("Documentation")
        Project.load(self.home / "demo.project").export(self.home / "demo.mp4")
        self.assertGreater((self.home / "demo.mp4").stat().st_size, 1000)

    def test_rehearsal(self):
        with AgentBrowser(pages=[self.url, self.url + "/docs"], mode="fast") as b:
            first = b.open(self.url)
            ref = next(i["ref"] for i in first["items"] if i["name"] == "Docs")
            with self.assertRaises(ShowflowSafetyError):
                b.rehearse(
                    [
                        {"action": "click", "target": "Docs"},
                        {"action": "click", "target": "Buy now"},
                    ]
                )
            self.assertNotIn("/docs", self.hits)
            b.rehearse(
                [
                    {"action": "click", "target": "Docs"},
                    {"action": "expect_visible", "text": "Documentation"},
                ]
            )
            with self.assertRaises(ValueError):
                b.click(ref)

    def test_indirect_actions(self):
        with AgentBrowser() as b, self.assertRaises(ShowflowSafetyError):
            b.open(self.url + "/ambiguous")
        with AgentBrowser(pages=[self.url + "/indirect", self.url + "/docs"]) as b:
            b.open(self.url + "/indirect")
            with self.assertRaises(ShowflowSafetyError):
                b.click("Show details", expect="Ready")
        self.assertNotIn("/docs", self.hits)

    def test_network(self):
        with AgentBrowser() as b:
            b.open(self.url)
            with self.assertRaises(ShowflowSafetyError):
                b.click("Buy now", expect="Ready")
            with self.assertRaises(ShowflowSafetyError), b.recording(self.home / "unsafe"):
                b.click("Show report", expect="Ready")
        self.assertFalse((self.home / "unsafe.project").exists())
        with AgentBrowser() as b, self.assertRaises(ShowflowSafetyError):
            b.open(self.url + "/bounce")
        self.assertNotIn("/charge", self.hits)
        self.assertNotIn("/checkout", self.hits)

    def test_login_and_reuse(self):
        profiles.create("mine")
        site = self.url + "/private"
        from playwright.sync_api import BrowserType

        launch = BrowserType.launch
        new_context = browser_cli._context

        def capture_context(*args):
            self.context = new_context(*args)
            return self.context

        def submit(page,gate):
            self.context.pages[0].locator("button").click()

        def headless(engine, **kwargs):
            kwargs["headless"] = True
            return launch(engine, **kwargs)

        with (
            patch.object(browser_cli, "_context", capture_context),
            patch.object(BrowserType, "launch", headless),
            patch("sys.stdin.isatty", return_value=True),
            patch("sys.stdout.isatty", return_value=True),
            patch.object(browser_cli,"wait_for_operator", submit),
        ):
            self.assertEqual(
                browser_cli.main(
                    [
                        "login",
                        "mine",
                        self.url + "/login",
                        "--check",
                        site,
                        "--marker",
                        "Workspace",
                    ],
                    profile=True,
                ),
                0,
            )
        for _ in range(2):
            with AgentBrowser(profile="mine") as b:
                self.assertEqual(b.preflight([site])[self.url], "authenticated")
                self.assertNotIn("private-test-cookie", str(b.open(site)))
                with self.assertRaises(ShowflowSafetyError):
                    b.open(self.url + "/docs")
        with AgentBrowser() as b, self.assertRaises(AuthenticationRequired):
            b.open(site)
        with profiles.session("mine") as sites:
            sites[self.url]["state"]["cookies"] = []
        with AgentBrowser(profile="mine") as b:
            with self.assertRaises(AuthenticationRequired):
                b.open(site)
            with self.assertRaises((ShowflowSafetyError, AuthenticationRequired)):
                b.open(site)

    def test_driver(self):
        out = StringIO()
        with (
            redirect_stdout(out),
            patch(
                "sys.stdin", StringIO('{"action":"click","target":"Docs"}\n{"action":"finish"}\n')
            ),
        ):
            result = browser_cli.main([self.url, "--allow", self.url + "/docs"])
        self.assertEqual(result, 0)
        self.assertIn("Documentation", out.getvalue())
