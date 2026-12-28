"""Profile maintenance and a constrained JSON-lines browser driver."""

import argparse
import json
import sys
from contextlib import ExitStack

from playwright.sync_api import sync_playwright

from . import profiles
from .agent_browser import (
    AgentBrowser,
    AuthenticationRequired,
    _authenticated,
    _context,
    _state,
)
from .browser_login import LoginGate, navigate, wait_for_operator
from .browser_safety import (
    _AUTH,
    Gate,
    ShowflowSafetyError,
    address,
    reject,
    words,
)
from .browser_tools import BrowserAdapter
from .credentials import child_env
from .privacy import scrub


def _login(opts):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise profiles.ProfileError("Manual sign-in requires an interactive terminal")
    origin, url = address(opts.url, login=True)
    if (
        not _AUTH.search(words(url.partition(origin)[2]))
        or not opts.marker.strip()
        or scrub(opts.marker) != opts.marker
    ):
        reject()
    pages = set()
    for value in [opts.check, *opts.allow]:
        site, approved = address(value)
        if site != origin:
            reject()
        pages.add(approved)
    check_url = address(opts.check)[1]
    with profiles.session(opts.name) as sites, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, env=child_env())
        try:
            ctx = _context(browser)
            gate = LoginGate(origin, pages, url, opts.identity_url, opts.callback)
            page = gate.install(ctx)
            navigate(page, gate, url)
            wait_for_operator(page, gate)
            if gate.blocked or gate.pending:
                reject()
            state = _state(ctx, origin)
            ctx.close()
            # A fresh, automation-restricted context proves the session works without the IdP.
            ctx = _context(browser, state)
            gate = Gate(origin, pages, private=True)
            page = gate.install(ctx)
            response = page.goto(check_url, wait_until="domcontentloaded")
            if (
                not response
                or not response.ok
                or not _authenticated(page, opts.marker)
                or gate.blocked
            ):
                raise AuthenticationRequired("Could not verify the signed-in marker")
            sites[origin] = {
                "check": check_url,
                "marker": opts.marker,
                "pages": sorted(pages),
                "state": _state(ctx, origin),
            }
        finally:
            browser.close()


def _profiles(opts):
    if opts.command == "list":
        print(*profiles.names(), sep="\n")
    elif opts.command == "create":
        profiles.create(opts.name)
    elif opts.command == "delete":
        if (
            not sys.stdin.isatty()
            or input("Type the profile name to remove local sessions: ") != opts.name
        ):
            raise profiles.ProfileError("Profile deletion cancelled")
        profiles.delete(opts.name)
    elif opts.command == "login":
        _login(opts)
    else:
        with AgentBrowser(profile=opts.name) as browser:
            print(json.dumps(browser.preflight(opts.sites)))


def _request(browser, req):
    return BrowserAdapter(browser).dispatch(req)


def _drive(opts):
    with AgentBrowser(
        profile=opts.profile, pages=[opts.url, *opts.allow], mode=opts.mode, visual=opts.visual
    ) as browser:
        initial = browser.open(opts.url)
        with ExitStack() as stack:
            if opts.project:
                stack.enter_context(browser.recording(opts.project, captions=True))
            print(json.dumps(initial), flush=True)
            for line in sys.stdin:
                req = json.loads(line)
                if req == {"action": "finish"}:
                    break
                print(json.dumps(_request(browser, req)), flush=True)
            else:
                raise RuntimeError("Driver disconnected without finish")


def main(argv, *, profile=False):
    p = argparse.ArgumentParser(prog="showflow profile" if profile else "showflow browser")
    if profile:
        sub = p.add_subparsers(dest="command", required=True)
        sub.add_parser("list")
        for name in ("create", "delete", "login", "check"):
            cmd = sub.add_parser(name)
            cmd.add_argument("name")
            if name == "login":
                cmd.add_argument("url")
                cmd.add_argument("--check", required=True)
                cmd.add_argument("--identity-url")
                cmd.add_argument("--callback")
                cmd.add_argument("--marker", required=True)
                cmd.add_argument("--allow", action="append", default=[])
            elif name == "check":
                cmd.add_argument("sites", nargs="+")
    else:
        p.add_argument("url")
        p.add_argument("--allow", action="append", default=[])
        p.add_argument("--profile")
        p.add_argument("--project")
        p.add_argument("--visual", action="store_true")
        p.add_argument("--mode", choices=["fast", "human", "teaching"], default="human")
    opts = p.parse_args(argv)
    try:
        (_profiles if profile else _drive)(opts)
    except (profiles.ProfileError, AuthenticationRequired, ShowflowSafetyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Exception:  # noqa: BLE001 - never print browser internals to the driver
        print(
            "Browser operation failed. Check the reviewed pages, dependencies and login.",
            file=sys.stderr,
        )
        return 1
    return 0
