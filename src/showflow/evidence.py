"""Evidence from the capture process. No page text, query strings or shell input."""
import hashlib
import json
import re
from pathlib import Path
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
  if (!nav.nextHopProtocol && nav.transferSize > 0) return 'no HTTP transport evidence';
  if (!document.body.innerText.trim() &&
      !document.querySelector('img,svg,video,canvas,input,iframe')) return 'empty document';
  const heading = document.querySelector('h1')?.innerText || '';
  const error = /^(?:404(?:\\b|$)|500(?:\\b|$)|page not found|internal server error|access denied|bad gateway|service unavailable|this site can.t be reached)/i;
  return [document.title, heading].some(s => error.test(s.trim())) ? 'error page' : '';
}"""


class Guard:
    def __init__(self, mode):
        self.mode = mode
        self.enabled = strict(mode)
        self.events = []
        self.failed = False
        self.status = None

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

    def detach(self):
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
        return self.check(page.url, page.evaluate(PROBE) if self.enabled else "")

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
