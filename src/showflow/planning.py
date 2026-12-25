"""Preflight and execute a constrained, locally approved browser walkthrough."""

import argparse
import json
import re
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from .api import Browser, Caption
from .caption_content import plain
from .captions import design
from .browser_runtime import launch_checked
from .doctor import command, ffmpeg, pillow, python_version
from .evidence import Guard, origin
from .privacy import scrub
from .record import locate

RISK = re.compile(
    r"\b(delete|remove|purchase|buy|pay|checkout|submit|send|logout|sign out|"
    r"sign in|log in|unsubscribe|confirm|authorize|transfer|revoke)\b",
    re.IGNORECASE,
)


def validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) - {
        "url",
        "steps",
        "ready",
        "resolution",
        "fps",
        "caption_style",
        "caption_design",
    }:
        raise ValueError(
            "Use a browser plan with url, steps and optional ready, resolution and fps"
        )
    url = plan.get("url")
    if (
        not isinstance(url, str)
        or not origin(url)
        or scrub(url) != url
        or urlsplit(url).query
    ):
        raise ValueError("Choose a public URL without tokens or query parameters")
    if plan.get("resolution", "1080p") not in ("1080p", "4k") or plan.get(
        "fps", 30
    ) not in (30, 60):
        raise ValueError("Choose 1080p or 4k and 30 or 60 fps")
    if "ready" in plan and (
        not isinstance(plan["ready"], str) or not plan["ready"].strip()
    ):
        raise ValueError("Choose a readiness selector")
    design(plan.get("caption_style","compact"), plan.get("caption_design",{}))
    steps = plan.get("steps")
    if not isinstance(steps, list) or len(steps) > 50:
        raise ValueError("Use up to 50 steps")
    for i, step in enumerate(steps, 1):
        if not isinstance(step, dict) or set(step) - {
            "action",
            "target",
            "path",
            "expect",
            "caption",
        }:
            raise ValueError(f"Unsupported fields in step {i}")
        action = step.get("action")
        if action not in ("show", "scroll", "click"):
            raise ValueError(
                f"Step {i} blocked. Only show, scroll and link navigation are supported"
            )
        fields = dict(step)
        if "caption" in fields:
            fields["caption"] = plain(fields["caption"])
        if not all(
            isinstance(v, str) and v.strip() and scrub(v) == v for v in fields.values()
        ) or not step.get("target"):
            raise ValueError(f"Invalid or sensitive step {i}")
        if action == "click":
            path = step.get("path", "")
            if not re.fullmatch(r"/(?!/)[^?#\\\s]*", path) or RISK.search(
                path.replace("-", " ")
            ):
                raise ValueError(f"Step {i} needs a read-only destination path")
        elif "path" in step:
            raise ValueError("Only link navigation accepts a path")


def target_for(page, step):
    target = locate(page, step["target"])
    if target.count() != 1 or not target.is_visible():
        raise ValueError("Missing or ambiguous target")
    if target.evaluate(
        "e=>!!(e.closest('[data-showflow-private]') || e.querySelector('[data-showflow-private]'))"
    ):
        raise ValueError("Protected target")
    if step["action"] == "click":
        link = target.evaluate("""e=>e.matches('a[href]:not([download]):not([onclick])') &&
            (!e.target || e.target==='_self') && [e.href, e.innerText, e.getAttribute('aria-label')]""")
        if (
            not link
            or link[0] != origin(page.url) + step["path"]
            or RISK.search(" ".join(filter(None, link[1:])))
        ):
            raise ValueError("Only an exact, same-origin navigation link is allowed")
    return target


def limit_requests(page, allowed):
    """Separate browser context only. Do not apply to a user's attached page."""

    def route(request_route):
        req = request_route.request
        if req.method not in ("GET", "HEAD") or (
            req.is_navigation_request()
            and (req.frame != page.main_frame or req.url.split("#")[0] not in allowed)
        ):
            request_route.abort()
        else:
            request_route.continue_()

    page.context.route("**/*", route)
    page.context.on("page", lambda new: new.close() if new != page else None)
    page.context.route_web_socket("**/*", lambda ws: ws.close())


def preflight(plan, *, inspect=False, follow=False, presentation=None):
    """Inspect the start page or rehearse by visiting allowlisted destinations directly."""
    from playwright.sync_api import sync_playwright

    from .privacy import Privacy

    if isinstance(plan, dict) and ("outline" in plan or "scenes" in plan) and "steps" not in plan:
        if inspect or follow:
            raise ValueError("Tutorial outlines support structural preflight only")
        from .continuity import evaluate
        if not (plan.get("scenes") or plan.get("outline")):
            raise ValueError("A tutorial requires at least one scene")
        check = evaluate(plan, browser_only=plan.get("browser_only", False))
        return {"ready": not (check["missing"] or check["unsupported"]),
                "checks": {"structural_only": True}, "actions_executed": 0, "continuity": check}
    validate_plan(plan)
    checks = {}
    for name, probe in (
        ("python", python_version),
        ("ffmpeg", ffmpeg),
        ("ffprobe", lambda: command("ffprobe", "-version")),
        ("fonts", pillow),
    ):
        try:
            probe()
            checks[name] = True
        except Exception:
            checks[name] = False
    results = []
    with sync_playwright() as pw:
        try:
            browser, _ = launch_checked(pw)
        except Exception:
            checks["chromium"] = False
        else:
            checks["chromium"] = True
            try:
                if inspect or follow:
                    page = browser.new_page(
                        service_workers="block",
                        accept_downloads=False,
                        viewport={"width": 1920, "height": 1080},
                    )
                    page.add_init_script(script=Privacy()._script())
                    allowed = {plan["url"].split("#")[0]}
                    limit_requests(page, allowed)
                    page.set_default_timeout(5000)
                    if follow:
                        from .record import ready
                        from .toolbar import Toolbar
                        from types import SimpleNamespace
                        page._scale = 2 if plan.get("resolution") == "4k" else 1
                        layout = presentation or {"browser_frame": "none"}
                        size = SimpleNamespace(scale=page._scale, viewport={"width":1920*page._scale})
                        Toolbar(size, layout)
                        page.set_viewport_size(size.viewport)
                        if layout.get("theme") in ("light", "dark"):
                            page.emulate_media(color_scheme=layout["theme"])
                    guard = Guard("strict")
                    guard.attach(page)
                    page.goto(plan["url"], wait_until="domcontentloaded", timeout=15000)
                    page.locator(plan.get("ready", "body")).wait_for(
                        state="visible", timeout=5000
                    )
                    guard.inspect(page)
                    if page.url != plan["url"]:
                        raise ValueError("Unexpected starting page")
                    if follow:
                        ready(page, layout)
                    checks["page"] = True
                    reachable = True
                    for step in plan["steps"]:
                        state = "deferred"
                        if reachable:
                            try:
                                target = target_for(page, step)
                                if follow:
                                    if step["action"] == "click":
                                        target.click(trial=True, timeout=3000)
                                        destination = origin(plan["url"]) + step["path"]
                                        if destination == page.url:
                                            raise ValueError("Destination already current")
                                        allowed.clear()
                                        allowed.add(destination)
                                        page.goto(destination, wait_until="domcontentloaded")
                                        if page.url != destination:
                                            raise ValueError("Unexpected destination")
                                        ready(page, layout)
                                        guard.inspect(page)
                                    else:
                                        target.scroll_into_view_if_needed(timeout=3000)
                                        if not target.evaluate("""e => {
                                            const r=e.getBoundingClientRect();
                                            const x=(Math.max(0,r.left)+Math.min(innerWidth,r.right))/2;
                                            const y=(Math.max(0,r.top)+Math.min(innerHeight,r.bottom))/2;
                                            return e.contains(document.elementFromPoint(x,y));
                                        }"""):
                                            raise ValueError("Covered target")
                                    if "expect" in step:
                                        locate(page, step["expect"]).wait_for(state="visible")
                                state = "located"
                            except Exception:
                                state = "blocked"
                                reachable = False
                        results.append(state)
                        if not follow and step["action"] == "click":
                            reachable = False
            except Exception:
                checks["page"] = False
            finally:
                browser.close()
    return {
        "ready": all(checks.values()) and "blocked" not in results,
        "checks": checks,
        "targets": results or ["unchecked"] * len(plan["steps"]),
        "actions_executed": 0,
    }


def perform_plan(rec, plan, progress=None, checkpoint=None, opening=None):
    """Perform only the approved actions and revalidate links at dispatch."""
    page = rec.page
    allowed = {plan["url"].split("#")[0]}
    limit_requests(page, allowed)
    page.set_default_timeout(12000)
    rec.open(plan["url"], ready_selector=plan.get("ready", "body"), **(opening or {}))
    if page.url != plan["url"]:
        raise ValueError("Unexpected starting page")
    for i, step in enumerate(plan["steps"], 1):
        if checkpoint:
            checkpoint()
        target = target_for(page, step)
        action = step["action"]
        options = {
            k: v for k, v in step.items() if k in ("caption", "expect", "path")
        }
        if action == "click":
            destination = origin(plan["url"]) + step["path"]
            allowed.clear()
            allowed.add(destination)
            node = target.element_handle()

            def recheck(locator, original=node, current=step):
                target_for(page, current)
                if not locator.evaluate("(el, original) => el === original", original):
                    raise ValueError("Navigation target changed during approach")

            page._sf_validate = recheck
            try:
                rec.click(target, **options)
            finally:
                vars(page).pop("_sf_validate", None)
                node.dispose()
            if page.url != destination:
                raise ValueError("Unexpected destination")
        elif action == "scroll":
            rec.scroll_to(target, **options)
        else:
            rec.show(target, **options)
        if progress:
            progress(i)


def capture(plan, directory, progress=None, checkpoint=None):
    from .session import Recorder

    validate_plan(plan)
    start = monotonic()
    directory = Path(directory)
    movie = directory / "recording.mp4"
    if movie.exists():
        raise FileExistsError(movie)
    with Recorder(
        directory / "recording",
        browser=Browser(name="none"),
        pace="adaptive",
        resolution=plan.get("resolution", "1080p"),
        fps=plan.get("fps", 30),
        isolated=True,
        diagnostics=True,
        captions=Caption(enabled=any("caption" in x for x in plan["steps"]),
                         style=plan.get("caption_style","compact"), **plan.get("caption_design",{})),
        provenance=True,
        qa=True,
    ) as rec:
        perform_plan(rec, plan, progress, checkpoint)
    if checkpoint:
        checkpoint()
    rec.export(movie, quality="fast")
    elapsed = monotonic() - start
    review = rec.review(ocr=False)
    review.save(directory / "review.json")
    report = rec.verify()
    return dict(
        report,
        elapsed_s=round(elapsed, 3),
        size_bytes=movie.stat().st_size,
        playback_s=round(review.scenes[-1]["end"], 3),
        review_issues=len(review.issues),
    )


def main(argv=None, *, benchmark=False):
    parser = argparse.ArgumentParser(
        prog="showflow benchmark" if benchmark else "showflow preflight"
    )
    if benchmark:
        parser.add_argument("output", type=Path)
        parser.add_argument("--resolution", choices=["1080p", "4k"], default="1080p")
        parser.add_argument("--fps", type=int, choices=[30, 60], default=30)
        args = parser.parse_args(argv)
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        report = capture(
            {
                "url": "https://docs.python.org/3/",
                "resolution": args.resolution,
                "fps": args.fps,
                "steps": [
                    {
                        "action": "click",
                        "target": 'a[href="tutorial/index.html"]:visible >> nth=0',
                        "path": "/3/tutorial/index.html",
                        "expect": "h1:has-text('The Python Tutorial')",
                    }
                ],
            },
            args.output,
        )
        report.update(
            fps=args.fps,
            resolution=args.resolution,
            real_time_factor=round(report["elapsed_s"] / report["playback_s"], 3),
        )
        (args.output / "benchmark.json").write_text(json.dumps(report, indent=2))
    else:
        parser.add_argument("plan", type=Path)
        parser.add_argument("--inspect", action="store_true")
        args = parser.parse_args(argv)
        report = preflight(
            json.loads(args.plan.read_text(encoding="utf-8")), inspect=args.inspect
        )
    print(json.dumps(report, indent=2))
    return 0 if report.get("ready", True) else 1


class Rehearsal:
    """Collect a restricted browser plan without opening pages or running actions."""

    def __init__(self, settings):
        self.plan = dict(
            steps=[], **{k: settings[k] for k in ("fps", "resolution") if k in settings}
        )
        self.report = None

    def open(self, url, *, ready_selector="body"):
        if "url" in self.plan:
            raise ValueError("A rehearsal has one starting page")
        self.plan.update(url=url, ready=ready_selector)

    def _add(self, action, target, **kwargs):
        if "url" not in self.plan or not isinstance(target, str):
            raise ValueError("Open the starting URL, then use string targets")
        selector = (
            target
            if target == "body" or target.startswith(("css=", "#", "[", ".", "xpath="))
            else "text=" + json.dumps(target, ensure_ascii=False)
        )
        self.plan["steps"].append(dict(action=action, target=selector, **kwargs))

    def click(self, target, *, path, **options):
        self._add("click", target, path=path, **options)

    def show(self, target, **options):
        self._add("show", target, **options)

    def scroll_to(self, target, **options):
        self._add("scroll", target, **options)

class CheckedPlan(Rehearsal):
    """Buffer a constrained walkthrough until it passes a separate rehearsal."""

    def __init__(self, recorder):
        self.recorder = recorder
        self.plan = dict(steps=[], resolution="4k" if recorder.scale == 2 else "1080p",
                         fps=recorder.fps)
        self.opening = {}

    def open(self, url, *, ready_selector="body", caption=""):
        super().open(url, ready_selector=ready_selector)
        self.opening = {"caption": caption}

    def run(self):
        rec = self.recorder
        rec.rehearsal = preflight(self.plan, follow=True, presentation=rec.plan)
        if not rec.rehearsal["ready"]:
            blocked = [i for i, state in enumerate(rec.rehearsal["targets"], 1) if state == "blocked"]
            raise ValueError(f"Rehearsal failed. Blocked steps {blocked}. Checks {rec.rehearsal['checks']}")
        with rec:
            perform_plan(rec, self.plan, opening=self.opening)

    def report(self):
        return self.recorder.report()
