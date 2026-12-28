"""Read-only, scoped browser sessions for supervising agents."""

import re
import tempfile
from contextlib import ExitStack, contextmanager
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError

from . import profiles
from .browser_safety import (
    Gate,
    address,
    reject,
    review_text,
    validate_step,
    words,
)
from .browser_tools import BrowserWorker, scene_options
from .browser_vision import read_button
from .director import Tools
from .evidence import CaptureError
from .feedback import StaleTarget
from .privacy import Privacy, scrub


class AuthenticationRequired(RuntimeError):
    """Use the separate, interactive profile login command before recording."""


def _guarded(fn):
    @wraps(fn)
    def call(self, *args, **kwargs):
        if not self._active:
            raise RuntimeError("Use an active AgentBrowser context")
        try:
            if self._gate and self._gate.blocked:
                reject()
            if any(scrub(kwargs[k]) != kwargs[k] for k in ("caption", "narration") if k in kwargs):
                reject()
            return fn(self, *args, **kwargs)
        except AuthenticationRequired:
            if self._gate:
                self._gate.blocked = True
            raise
        except StaleTarget:
            raise ValueError("Stale target. Take another snapshot") from None
        except (BrowserError, CaptureError) as exc:
            if self._gate and self._gate.blocked:
                reject()
            if isinstance(exc, CaptureError):
                raise
            raise RuntimeError(
                "Browser action failed verification. Inspect the page again."
            ) from None

    return call


def _context(browser, state=None):
    return browser.new_context(
        storage_state=state,
        accept_downloads=False,
        permissions=[],
        service_workers="block",
        viewport={"width": 1920, "height": 1080},
    )


_LOGIN_FIELDS = (
    "input[type=password]:visible,input[autocomplete=one-time-code]:visible,"
    'input[autocomplete=username]:visible,input[autocomplete^="cc-"]:visible'
)


def _authenticated(page, marker):
    try:
        item = page.get_by_text(marker, exact=True)
        item.first.wait_for(state="visible", timeout=4500)
        return item.count() == 1 and not page.locator(_LOGIN_FIELDS).count()
    except BrowserError:
        return False


def _state(context, origin):
    state = context.storage_state()
    host = urlsplit(origin).hostname
    state["cookies"] = [c for c in state["cookies"] if c["domain"].lstrip(".") == host]
    state["origins"] = [s for s in state["origins"] if s["origin"] == origin]
    for site in state["origins"]:
        site["localStorage"] = [
            v
            for v in site["localStorage"]
            if not re.search(
                "password|passwd|passcode|one.time|otp|credit.card|cvv", v["name"], re.IGNORECASE
            )
        ]
    return state


# Only controls used to read, navigate or filter the current page.
_READ = re.compile(
    r"^(?:view|show|hide|expand|collapse|open|close|read|search|filter|sort|"
    r"toggle|browse|help|menu|learn|details|overview|compare|documentation|docs|"
    r"previous page|next page|back|forward|this week|last week)\b"
)
_META = """el => {
 const group=el.closest('dialog,[role=dialog],[role=alertdialog],form,fieldset');
 const panel=el.closest('article,section,li,[role=group]');
 return {bad:!!(el.closest('form,[contenteditable=true],[data-showflow-private]') ||
    el.matches(':disabled,[download],[aria-disabled=true],[form],[formaction],[target=_blank]')),
    local: [el.innerText,el.title,el.id,el.getAttribute('aria-label'),el.getAttribute('name'),
      ...['aria-labelledby','aria-describedby'].flatMap(k=>(el.getAttribute(k)||'').split(' ').map(
          id=>document.getElementById(id)?.innerText)),
      el.getAttribute('data-action'), el.getAttribute('onclick'),group?.innerText,
      panel?.querySelector('h1,h2,h3,legend')?.innerText,
      el.parentElement?.matches('div,li,section,article') && el.parentElement.childElementCount < 4 ? el.parentElement?.innerText : ''].join(' '),
    link:el.href||'', type:el.type||''};
}"""


class AgentBrowser:
    """A Playwright browser with one guarded action surface and optional private sessions."""

    def __init__(
        self,
        *,
        profile=None,
        pages=(),
        mode="human",
        privacy=None,
        worker=None,
        retries=2,
        visual=False,
    ):
        if profile is not None:
            profiles._name(profile)
        if mode not in ("fast", "human", "teaching") or isinstance(pages, str):
            raise ValueError("Choose fast, human or teaching and a sequence of reviewed URLs")
        if type(retries) is not int or not 0 <= retries <= 5 or type(visual) is not bool:
            raise ValueError("Use 0–5 discovery retries and a boolean visual option")
        self._worker = worker
        self._retry_limit = retries
        self._visual = visual
        self._name = profile
        self._pages = frozenset(address(url)[1] for url in pages)
        self._mode, self._privacy = mode, privacy if privacy is not None else Privacy()
        self._gate = self._rec = self._context = None
        self._active = False
        self._serial = 0
        self._refs = {}

    def __enter__(self):
        if self._active:
            raise RuntimeError("Session is already active")
        with ExitStack() as stack:
            self._sites = stack.enter_context(profiles.session(self._name)) if self._name else {}
            worker = self._worker or stack.enter_context(BrowserWorker())
            if not worker._engine or worker._busy:
                raise RuntimeError("Use an active, idle BrowserWorker")
            worker._busy = True
            stack.callback(setattr, worker, "_busy", False)
            self._browser = worker._engine
            stack.callback(self._close_context)
            self._baseline = {}
            self._ids = {}
            self._images = {}
            self._cache = {}
            self._retries = 0
            self._signature = None
            self._replaying = False
            self._stack = stack.pop_all()
        self._active = True
        return self

    def __exit__(self, *exc):
        self._active = False
        try:
            if exc[0] is None:
                try:
                    self._refresh()
                except BaseException:
                    self._stack.close()
                    raise
            self._stack.__exit__(*exc)
        finally:
            self._gate = self._context = self._page = self._tools = self._sites = None
            self._refs.clear()
            self._ids.clear()
            self._cache.clear()
            self._images.clear()
            self._baseline.clear()
            self._signature = self._browser = None

    def _close_context(self):
        if self._context:
            try:
                self._context.close()
            except BrowserError:
                self._browser.close()
                raise

    def _refresh(self):
        if self._name and self._gate and not self._gate.blocked and self._gate.verified(self._page):
            entry = self._sites[self._gate.origin]
            entry["state"] = _state(self._context, self._gate.origin)

    def _scope(self, url):
        origin, url = address(url)
        if self._name:
            if origin not in self._sites:
                raise AuthenticationRequired("Run showflow profile login for this site first")
            allowed = set(self._sites[origin]["pages"])
            if self._pages:
                allowed &= self._pages
        else:
            allowed = set(self._pages) or {url}
        if url not in allowed:
            reject()
        return origin, url, allowed

    def _verify(self):
        if self._gate is None:
            raise RuntimeError("Open a reviewed page first")
        if (
            self._gate.blocked
            or self._page.url not in self._gate.pages
            or not self._gate.verified(self._page)
        ):
            reject()
        if self._page.locator(_LOGIN_FIELDS).count():
            raise AuthenticationRequired("Authentication required outside the recording")
        dialogs = self._page.locator(
            "dialog:visible,[role=dialog]:visible,[role=alertdialog]:visible"
        )
        for attempt in range(self._retry_limit + 1):
            current = dialogs.all()
            if not current:
                break
            for dialog in current:
                review_text(dialog.inner_text(timeout=500))
            if attempt == self._retry_limit:
                reject()
            self._retries += 1
            self._page.wait_for_timeout(150 * (attempt + 1))
        if not self._gate.verified(self._page) or self._page.locator(_LOGIN_FIELDS).count():
            reject()
        self._page.evaluate(self._privacy._script())
        if self._gate.blocked:
            reject()

    def _auth(self, context, gate, entry):
        page = gate.page
        gate.assets = frozenset(entry["pages"])
        try:
            response = page.goto(entry["check"], wait_until="domcontentloaded", timeout=15000)
            if (
                not response
                or not response.ok
                or gate.blocked
                or not _authenticated(page, entry["marker"])
            ):
                raise AuthenticationRequired("Session expired or login marker missing")
        except BrowserError:
            raise AuthenticationRequired("Could not verify this session") from None
        entry["state"] = _state(context, gate.origin)

    @_guarded
    def preflight(self, services):
        """Check saved login markers in isolated, unrecorded contexts."""
        if self._rec or isinstance(services, str):
            raise ValueError("Check a list of sites outside recording")
        report = {}
        for site in services:
            origin, _ = address(site if "://" in site else "https://" + site)
            report[origin] = "login_required"
            entry = self._sites.get(origin)
            if entry:
                ctx = _context(self._browser, entry["state"])
                try:
                    gate = Gate(origin, [entry["check"]], private=True)
                    gate.install(ctx)
                    self._auth(ctx, gate, entry)
                    report[origin] = "authenticated"
                except AuthenticationRequired:
                    pass
                finally:
                    ctx.close()
        return report

    @_guarded
    def open(self, url, *, caption=""):
        """Visit an exact approved URL, checking stored authentication off camera."""
        origin, url, allowed = self._scope(url)
        if not self._gate or self._gate.origin != origin or url not in self._gate.pages:
            if self._rec:
                reject()
            if self._context:
                self._refresh()
                self._context.close()
            entry = self._sites.get(origin)
            self._context = _context(self._browser, entry["state"] if entry else None)
            self._gate = Gate(origin, [entry["check"]] if entry else allowed, private=bool(entry))
            self._page = self._gate.install(self._context)
            self._page.set_default_timeout(6000)
            self._tools = Tools(self._page, None)
            if entry:
                self._auth(self._context, self._gate, entry)
                self._gate.pages = frozenset(allowed)
        self._refs.clear()
        self._ids.clear()
        self._images.clear()
        self._baseline.clear()
        response = self._page.goto(url, wait_until="domcontentloaded", timeout=15000)
        if not response or not response.ok:
            raise RuntimeError("Navigation did not succeed")
        self._verify()
        if self._rec:
            self._rec._overview({"caption": caption})
        return self.snapshot()

    @_guarded
    def snapshot(self, query="", *, skip=0, delta=False):
        return self._snapshot(query, skip=skip, delta=delta)

    def _snapshot(self, query="", *, skip=0, delta=False, _internal=False):
        """Return compact references. No DOM, input values, URLs or storage are returned."""
        self._verify()
        batch = self._tools.scan(query, skip)
        items = []
        for item in batch["items"]:
            if item["tag"] in ("input", "textarea", "select", "pre"):
                continue
            ref = self._remember(item)
            label = item["name"]
            if "@" in label or re.search(r"\b[\w-]{32,}\b|\d{6,}|https?://", label):
                label = "[redacted]"
            role = (
                item["role"]
                if item["role"] in ("button", "tab", "link", "heading", "alert", "dialog")
                else item["tag"]
            )
            items.append({"ref": ref, "role": role, "name": label, "visible": item["visible"]})
        key = (query, skip)
        current = {i["ref"]: i.copy() for i in items}
        old = self._baseline.get(key)
        if not _internal:
            if len(self._baseline) >= 16 and key not in self._baseline:
                self._baseline.pop(next(iter(self._baseline)))
            self._baseline[key] = current
        if delta:
            prior = old or {}
            return {
                "items": [i for i in items if prior.get(i["ref"]) != i],
                "removed": [r for r in prior if r not in current],
                "reset": old is None,
                "total": batch["total"],
            }
        return {"items": items, "total": batch["total"]}

    def _remember(self, item):
        _, _, _, stamp = self._tools.refs[item["id"]]
        key = (*stamp, item["name"], item["role"], item["disabled"])
        ref = self._ids.get(key)
        if ref is None or ref not in self._refs:
            self._serial += 1
            ref = f"e{self._serial}"
            self._ids[key] = ref
        self._refs[ref] = item["id"]
        while len(self._ids) > 512:
            expired = self._ids.pop(next(iter(self._ids)))
            self._refs.pop(expired, None)
            self._images.pop(expired, None)
        return ref

    @_guarded
    def visual_target(self, label):
        """Return one verified image-only button reference. Never click raw pixels."""
        self._verify()
        review_text(label, action=True)
        if not self._visual or not _READ.match(words(label)):
            reject()
        matches = []
        for offset in range(0, 128, 16):
            batch = self._tools.scan("", offset, visual=True)
            if batch["total"] > 128:
                reject()
            for item in batch["items"]:
                if item["tag"] != "button" or not item["visible"]:
                    continue
                if item["name"]:
                    if item["name"] == label:
                        reject()
                    continue
                locator, _, _ = self._tools.resolve(item["id"])
                if read_button(locator) == label:
                    matches.append(self._remember(item))
            if offset + 16 >= batch["total"]:
                break
        if len(matches) != 1:
            reject()
        self._images[matches[0]] = label
        return matches[0]

    def _target(self, target):
        if not isinstance(target, str) or not target.strip():
            reject()
        if not re.fullmatch(r"e\d+", target):
            review_text(target, action=True)
            for attempt in range(self._retry_limit + 1):
                matches = [
                    i["ref"]
                    for i in self._snapshot(target, _internal=True)["items"]
                    if i["name"] == target
                ]
                if matches or attempt == self._retry_limit:
                    break
                self._retries += 1
                self._page.wait_for_timeout(150 * (attempt + 1))
            if len(matches) != 1:
                raise ValueError("Find a unique control with snapshot()")
            target = matches[0]
        if target not in self._refs:
            raise ValueError("Stale target. Take another snapshot")
        try:
            locator, info, _ = self._tools.resolve(self._refs[target])
        except StaleTarget:
            # A positional selector may move while the exact DOM node survives.
            old = self._tools.refs.get(self._refs[target])
            if not old or not self._retry_limit or target in self._images:
                raise
            self._retries += 1
            fresh = self._snapshot(old[2]["name"], _internal=True)
            if not any(i["ref"] == target for i in fresh["items"]):
                raise
            locator, info, _ = self._tools.resolve(self._refs[target])
        if target in self._images:
            label = read_button(locator)
            if label != self._images[target]:
                reject()
            info = {**info, "name": label}
        return locator, info, target

    def _check_target(self, el, info, clicking):
        meta = el.evaluate(_META)
        if meta["bad"] or info["disabled"]:
            reject()
        review_text(info["name"], action=clicking)
        review_text(meta["local"])
        href = meta["link"]
        if href:
            if info["tag"] != "a" or not href.startswith(("https://", "http://")):
                reject()
            if address(href)[1] not in self._gate.pages:
                reject()
        elif clicking and (
            info["tag"] not in ("button", "summary") or not _READ.match(words(info["name"]))
        ):
            reject()
        return href

    @_guarded
    def click(self, target, *, expect=None, caption="", narration="", delta=False):
        """Verify the destination URL or a newly visible, exact result."""
        self._verify()
        locator, info, target = self._target(target)
        href = self._check_target(locator, info, True)
        self._fingerprint(locator, info, href)
        before = self._signature
        scene = scene_options(self._mode, caption, narration)
        if expect is not None and (
            not isinstance(expect, str) or not expect.strip() or scrub(expect) != expect
        ):
            reject()
        if not expect and (not href or href == self._page.url):
            raise ValueError("Provide expect= for a visible change")
        result = self._page.get_by_text(expect, exact=True) if expect else None
        if result and result.first.is_visible():
            raise ValueError("Expected result is already visible")

        def arm(el):
            checked, current, _ = self._target(target)
            self._verify()
            if current != info or self._check_target(checked, current, True) != href:
                reject()
            self._fingerprint(checked, current, href)
            if self._signature != before:
                reject()
            checked.evaluate("el=>{window.__sfArmed={el,html:el.outerHTML}}")

        if self._rec:
            # Move into the correct scrollable panel before approaching a distant target.
            if not locator.evaluate("""e=>{const r=e.getBoundingClientRect();
                return r.top>=0 && r.bottom<=innerHeight && r.left>=0 && r.right<=innerWidth}"""):
                self.scroll_to(target)
            self._page._sf_validate = arm
            try:
                proof = {"expect": {"text": expect}} if result else {"path": urlsplit(href).path}
                self._rec.click(locator, caption=caption, **proof, **scene)
            finally:
                del self._page._sf_validate
        else:
            locator.click(trial=True)
            if self._mode != "fast":
                locator.hover()
                self._page.wait_for_timeout(300 if self._mode == "teaching" else 100)
            arm(locator)
            locator.click()
        self._page.wait_for_timeout(100)
        self._verify()
        if href and self._page.url != href:
            raise RuntimeError("Unexpected destination")
        if expect:
            self.expect_visible(expect)
        self._verify()
        return self.snapshot(delta=delta)

    def _fingerprint(self, locator, info, href):
        current = (
            self._page.url,
            info["tag"],
            info["role"],
            info["name"],
            href,
            locator.evaluate(_META)["local"],
        )
        if self._replaying and self._signature is not None and self._signature != current:
            raise ValueError("Cached control changed. Rehearse again.")
        self._signature = current

    @_guarded
    def rehearse(self, steps, *, cache=None):
        """Validate a sequence first, then exercise it off camera on the current page."""
        if self._rec:
            raise RuntimeError("Rehearse before recording")
        plan = [validate_step(step) for step in steps]
        if any(re.fullmatch(r"e\d+", args.get("target", "")) for _, args in plan) and cache:
            raise ValueError("Use exact labels for reusable steps")
        if cache and (not isinstance(cache, str) or len(cache) > 64 or len(self._cache) >= 32):
            raise ValueError("Use a short cache name and at most 32 plans")
        if cache:
            self._cache.pop(cache, None)
        start = self._page.url
        recorded = []
        for action, kwargs in plan:
            self._signature = None
            try:
                getattr(self, action)(**kwargs)
                recorded.append((action, kwargs, self._signature))
            finally:
                self._signature = None
        if cache:
            self._cache[cache] = (start, recorded)
        return self.snapshot()

    @_guarded
    def replay(self, cache):
        """Reuse a successful rehearsal only on the original page and session."""
        self._verify()
        start, plan = self._cache.pop(cache)
        if self._page.url != start:
            reject()
        self._replaying = True
        try:
            for action, kwargs, signature in plan:
                self._signature = signature
                getattr(self, action)(**kwargs)
        finally:
            self._signature = None
            self._replaying = False
        self._cache[cache] = (start, plan)
        return self.snapshot()

    @_guarded
    def scroll_to(self, target, *, caption="", narration=""):
        self._verify()
        locator, info, _ = self._target(target)
        href = self._check_target(locator, info, False)
        self._fingerprint(locator, info, href)
        if self._rec:
            self._rec.scroll_to(
                locator, caption=caption, **scene_options(self._mode, caption, narration)
            )
        else:
            locator.scroll_into_view_if_needed()
        self._verify()
        if not locator.evaluate(
            "el=>{const r=el.getBoundingClientRect();return r.bottom>0 && r.top<innerHeight}"
        ):
            raise RuntimeError("Target remains outside the viewport")

    @_guarded
    def expect_visible(self, text):
        self._verify()
        self._page.get_by_text(text, exact=True).wait_for(state="visible")
        self._verify()
        return True

    @contextmanager
    def recording(self, project, *, resolution="1080p", fps=60, captions=False):
        """Record guarded methods only. No login or raw Playwright handle is exposed."""
        if not self._active or self._rec:
            raise RuntimeError("Open a verified browser page first")
        self._verify()
        dest = Path(project).expanduser().absolute()
        if dest.suffix != ".project":
            dest = Path(str(dest) + ".project")
        if (
            dest.exists()
            or dest.is_symlink()
            or (Path.home() / ".showflow").resolve() in dest.resolve().parents
        ):
            raise ValueError("Choose a fresh project path outside the profile store")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
            with self._take(Path(stage) / "take", resolution, fps, captions) as rec:
                yield self
            self._verify()
            rec.project.root.rename(dest)

    @contextmanager
    def _take(self, project, resolution, fps, captions):
        from .api import Caption
        from .session import Recorder

        rec = Recorder(
            project,
            page=self._page,
            resolution=resolution,
            fps=fps,
            privacy=self._privacy,
            captions=Caption(enabled=captions),
            pace={"teaching": "guided", "fast": "brisk", "human": "natural"}[self._mode],
        )
        rec.guard._transport = self._gate.verified
        with rec:
            self._rec = rec
            try:
                self._verify()
                rec._overview({})
                yield rec
                self._verify()
                self._page.wait_for_timeout(200)
                self._verify()
            finally:
                self._rec = None
