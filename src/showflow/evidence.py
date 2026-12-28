"""Evidence from the capture process. No page text, query strings or shell input."""
import hashlib
import json
import re
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from PIL import Image


class CaptureError(ValueError):
    """An observed source or result could not be verified."""


def strict(mode):
    if mode not in ("strict", "fixture"):
        raise ValueError("authenticity must be 'strict' or 'fixture' (tests only)")
    return mode == "strict"


def origin(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise CaptureError("Open a live HTTP(S) page without embedded credentials")
    return f"{parts.scheme}://{parts.netloc}"


# A document.open/write cycle can retain the old HTTP URL. Remember its root.
PROBE = """() => {
  const root = document.documentElement;
  if (!root || !document.body || (window.__sfRoot && window.__sfRoot !== root))
    return 'missing or replaced document';
  window.__sfRoot = root;
  const nav = performance.getEntriesByType('navigation')[0];
  if (!nav || nav.responseStatus >= 400) return 'failed navigation';

  if (!document.body.innerText.trim() &&
      !document.querySelector('img,svg,video,canvas,input,iframe')) return 'empty document';
  const heading = document.querySelector('h1')?.innerText || '';
  const error = /^(?:404(?:\\b|$)|500(?:\\b|$)|page not found|internal server error|access denied|bad gateway|service unavailable|this site can.t be reached)/i;
  if ([document.title, heading].some(s => error.test(s.trim()))) return 'error page';
  return !nav.nextHopProtocol && nav.transferSize > 0 ? 'no HTTP transport evidence' : '';
}"""


class Guard:
    def __init__(self, mode):
        self.mode = mode
        self.enabled = strict(mode)
        self.events = []
        self.failed = False
        self.status = None
        self._transport = None
        self._prior_text = None

    def reject(self, reason):
        self.failed = True
        raise CaptureError(reason)

    def attach(self, page):
        if not self.enabled:
            return
        self.page = page
        page.on("response", self.response)
        self.had_override = "set_content" in vars(page)
        self.original = page.set_content
        page.set_content = self.injected

    def clear_baseline(self):
        if self._prior_text is not None:
            self._prior_text.dispose()
            self._prior_text = None

    def before_click(self, page, target, expected, *, check_text):
        """Sample after approach/hover, immediately before the real click."""
        self.clear_baseline()
        self.click_url = page.url
        self.was_focused = target.evaluate("e => e === document.activeElement")
        self.prior_result = self.result_state(expected) if expected is not None else None
        if check_text:
            # A later expect_text() can name any string. Keep the baseline in
            # the browser only, out of project files and diagnostic reports.
            self._prior_text = page.evaluate_handle(r"""() => {
                const seen = new Set();
                for (const el of document.querySelectorAll('body, body *')) {
                    const r = el.getBoundingClientRect();
                    if (!r.width || !r.height || r.bottom <= 0 || r.right <= 0 ||
                        r.top >= innerHeight || r.left >= innerWidth ||
                        getComputedStyle(el).visibility !== 'visible') continue;
                    seen.add((el.innerText ?? el.textContent).trim().replace(/\s+/g, ' '));
                    seen.add(el.textContent.trim().replace(/\s+/g, ' '));
                }
                return seen;
            }""")

    @staticmethod
    def result_state(locator):
        # Exclude transient presentation (cursor, hover styles and focus).
        state = locator.evaluate_all("""els => els.filter(e => {
            const r = e.getBoundingClientRect();
            return r.width && r.height && getComputedStyle(e).visibility === 'visible';
        }).map(e => [e.innerText ?? e.textContent, e.checked, e.selected,
            ...['aria-pressed','aria-checked','aria-selected','aria-expanded',
                'aria-valuenow'].map(key => e.getAttribute(key))])""")
        return hashlib.sha256(json.dumps(state).encode()).digest() if state else None

    def check_result_change(self, page, expected):
        # A persistent status element may update asynchronously. Its mere
        # disappearance during a re-render is not a successful assertion.
        deadline = monotonic() + 1.5
        while True:
            result = self.result_state(expected)
            if result is not None and result != self.prior_result:
                return
            if monotonic() >= deadline:
                self.reject("No visible change in the expected element after the click")
            page.wait_for_timeout(75)

    def check_text_change(self, text):
        event = self.events[-1]
        if (self.enabled and event['action'] == 'click' and not event['outcome']
                and self._prior_text is not None
                and self._prior_text.evaluate("(seen, value) => seen.has(value)", " ".join(text.split()))):
            self.reject("Expected text was already visible before the click")

    def detach(self):
        self.clear_baseline()
        if self.enabled:
            self.page.remove_listener("response", self.response)
            if self.had_override:
                self.page.set_content = self.original
            else:
                del self.page.set_content

    def injected(self, *args, **kwargs):
        self.reject("set_content cannot supply a live recording")

    def response(self, response):
        if response.request.is_navigation_request() and response.frame == self.page.main_frame:
            self.status = response.status
            if self.status >= 400:
                self.failed = True

    def check(self, url, problem):
        if self.failed:
            reason = f"HTTP {self.status}" if self.status and self.status >= 400 else "Capture failed"
            self.reject(f"{reason}. Start a fresh recording.")
        if self.enabled:
            if problem:
                self.reject(problem)
            try:
                return origin(url)
            except CaptureError:
                self.failed = True
                raise

    def inspect(self, page):
        problem = page.evaluate(PROBE) if self.enabled else ""
        # Chromium omits nextHopProtocol for intercepted navigations. Only the
        # internal network gate has evidence of a successful, unmodified fetch.
        if problem == "no HTTP transport evidence" and self._transport and self._transport(page):
            problem = ""
        return self.check(page.url, problem)

    def observe(self, page, action, outcome=None):
        source = self.inspect(page)
        self.events.append(dict(action=action, origin=source, status=self.status, outcome=outcome))

    def require_result(self):
        if self.enabled and self.events:
            last = self.events[-1]
            if last["action"] == "click" and not last["outcome"]:
                self.reject("Click has no confirmed outcome. Supply expect=, path= or call expect_text().")

    def report(self, method="playwright"):
        warnings = [f"Scene {i}: outcome not asserted" for i, event in enumerate(self.events, 1)
                    if event["action"] in ("click", "press", "type", "scene") and not event["outcome"]]
        if not self.enabled:
            warnings.append("Test fixture. Source checks disabled.")
        return dict(version=1, capture_method=method, authenticity=self.mode,
                    events=self.events, warnings=warnings)


def audit(root, info):
    """Check stored frame references and sample each scene before rendering."""
    warnings = []
    if not info["scenes"]:
        raise CaptureError("Empty recording")
    seen = set()
    for i, scene in enumerate(info["scenes"], 1):
        runs = scene["runs"]
        if not runs:
            raise CaptureError(f"Scene {i} has no frames")
        keys = {run[1] for run in runs}
        for key in keys - seen:
            if not re.fullmatch("[0-9a-f]{64}", key):
                raise CaptureError("Invalid frame reference")
            frame = root / "capture" / (key + ".jpg")
            if hashlib.sha256(frame.read_bytes()).hexdigest() != key:
                raise CaptureError(f"Scene {i} has modified capture data")
        seen.update(keys)
        if len(keys) == 1 and sum(run[0] for run in runs) >= 5 * info["fps"]:
            warnings.append(f"Scene {i}: static page for at least five seconds")
        for index in {0, len(runs)//2, len(runs)-1}:
            with Image.open(root / "capture" / (runs[index][1] + ".jpg")) as image:
                low, high = image.convert("L").getextrema()
                if high - low < 3:
                    raise CaptureError(f"Scene {i} contains a blank frame")
    return warnings


def sidecar(output, report):
    path = Path(output).with_suffix(".provenance.json")
    with Path(output).open("rb") as movie:
        digest = hashlib.file_digest(movie, "sha256").hexdigest()
    path.write_text(json.dumps(dict(report, output_sha256=digest), indent=2))
