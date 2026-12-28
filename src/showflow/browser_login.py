"""Human-only, scoped sign-in. No agent actions or recording during this phase."""

import re
import sys
from urllib.parse import parse_qs, urljoin, urlsplit

from .browser_safety import _AUTH, Gate, address, reject, words


class LoginGate(Gate):
    def __init__(self, origin, pages, login, identity=None, callback=None):
        super().__init__(origin, pages | {login}, login_url=login)
        self.identity = self.callback = self.pending = None
        self.hops = 0
        self._state = None
        if bool(identity) != bool(callback):
            reject()
        if identity:
            provider, self.identity = address(identity, login=True)
            site, self.callback = address(callback, login=True)
            if (
                site != origin
                or provider == origin
                or not _AUTH.search(words(urlsplit(identity).path))
                or not re.fullmatch(r".*/(?:callback|sso|return)", urlsplit(callback).path)
            ):
                reject()

    def destination(self, url):
        base, _, query = url.partition("?")
        if "#" in url or len(url) > 4096:
            reject()
        if self.identity and base in (self.identity, self.callback):
            params = parse_qs(query, strict_parsing=True, keep_blank_values=True, max_num_fields=12)
            keys = (
                {"state", "code"}
                if base == self.callback
                else {
                    "client_id",
                    "redirect_uri",
                    "state",
                    "nonce",
                    "scope",
                    "response_type",
                    "code_challenge",
                    "code_challenge_method",
                }
            )
            if params.keys() - keys or any(len(v) != 1 for v in params.values()):
                reject()
            if (
                params.get("redirect_uri", [self.callback]) != [self.callback]
                or params.get("response_type", ["code"]) != ["code"]
                or set(params.get("scope", [""])[0].split()) - {"openid", "profile", "email"}
            ):
                reject()
            return base
        if url not in self.pages:
            reject()
        return url

    def authorize(self, req):
        if req.resource_type != "document":
            return super().authorize(req)
        base = self.destination(req.url)
        if req.method == "GET":
            params = parse_qs(urlsplit(req.url).query)
            if base == self.identity:
                self._state = params.get("state")
            if base == self.callback:
                if not self._state or params.get("state") != self._state or not params.get("code"):
                    reject()
                self._state = None
            return
        if req.method != "POST" or base not in (self.login_url, self.identity):
            reject()
        if self.page.url.partition("?")[0] != base:
            reject()

    def redirect(self, req, response):
        if (
            req.resource_type != "document"
            or response.status not in (302, 303)
            or self.pending
            or self.hops >= 8
            or not response.headers.get("location")
        ):
            reject()
        url = urljoin(req.url, response.headers["location"])
        self.destination(url)
        self.pending = url
        self.hops += 1


def wait_for_operator(page, gate):
    # The sync Playwright event loop must continue serving requests during login.
    print("Sign in in Chromium. Press Enter here when finished.", flush=True)
    if sys.platform == "win32":
        import msvcrt

        def ready():
            return msvcrt.kbhit() and msvcrt.getwch() == "\r"
    else:
        import select

        def ready():
            if not select.select([sys.stdin], [], [], 0)[0]:
                return False
            if not sys.stdin.readline():
                reject()
            return True

    while True:
        page.wait_for_timeout(100)
        if gate.blocked:
            reject()
        if gate.pending:
            target, gate.pending = gate.pending, None
            navigate(page, gate, target)
        elif ready():
            return


def navigate(page, gate, url):
    from playwright.sync_api import Error as BrowserError

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
    except BrowserError:
        if not gate.pending or gate.blocked:
            reject()
