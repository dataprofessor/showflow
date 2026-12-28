"""Reusable Chromium process, external tool protocol and local measurements."""

import json
import math
from contextlib import ExitStack
from time import perf_counter

from playwright.sync_api import sync_playwright

from .browser_runtime import launch_checked
from .browser_safety import ShowflowSafetyError, reject, validate_step


class BrowserWorker:
    """One local Chromium process. Each sequential job gets fresh isolated contexts."""

    def __init__(self):
        self._engine = None
        self._busy = False

    def __enter__(self):
        if self._engine is not None:
            raise RuntimeError("Worker is already running")
        with ExitStack() as stack:
            engine, self.runtime = launch_checked(stack.enter_context(sync_playwright()))
            stack.callback(engine.close)
            self._stack = stack.pop_all()
        self._engine = engine
        return self

    def __exit__(self, *exc):
        try:
            self._stack.close()
        finally:
            self._engine = None

    def session(self, **options):
        """Create a guarded browser job. Call inside the worker context."""
        from .agent_browser import AgentBrowser

        return AgentBrowser(worker=self, **options)


class BrowserAdapter:
    """JSON tool interface for external planners. The host owns the browser and scope."""

    def __init__(self, browser):
        self._session = browser

    def dispatch(self, request):
        """Dispatch only typed read-only calls. Never execute a supplied script."""
        action, args = validate_step(request)
        return getattr(self._session, action)(**args)

    def run(self, choose, *, limit=25):
        """Give a trusted planner a snapshot followed by verified results until finish."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Choose 1 to 100 steps")
        result = self._session.snapshot()
        for count in range(limit + 1):
            request = choose(result)
            if request == {"action": "finish"}:
                return count
            if count == limit:
                break
            result = self.dispatch(request)
        raise RuntimeError("Planner exceeded its action budget")


def scene_options(mode, caption, narration):
    """Budget reading time after an action. Preserve caption and narration opt-in."""
    if not caption and not narration:
        return {"hold": "auto"}
    rate = {"teaching": 2.25, "human": 2.8, "fast": 3.6}[mode]
    seconds = max(len(caption.split()) / rate, len(narration.split()) / 2.5)
    return {
        "hold": min(60, round(max(1.2, seconds + 0.45), 2)),
        "sync": "settled",
        "narration": narration or None,
    }


def benchmark_browser(url, steps=(), *, pages=(), runs=3):
    """Measure real public reads in isolated jobs. Never run on metered services."""
    if type(runs) is not int or not 2 <= runs <= 30:
        raise ValueError("Choose 2 to 30 runs")
    plan = list(steps)
    for step in plan:
        validate_step(step)
    scope = [url, *pages]
    rows = []
    timings = []
    started = perf_counter()
    with BrowserWorker() as worker:
        launch = perf_counter() - started
        for index in range(runs):
            start = perf_counter()
            with worker.session(pages=scope, mode="fast") as browser:
                result = browser.open(url)
                ready = perf_counter() - start
                adapter = BrowserAdapter(browser)

                def size(data):
                    return len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode())

                volume = size(result)
                complete = 0
                try:
                    for step in plan:
                        before = perf_counter()
                        result = adapter.dispatch(step)
                        timings.append((perf_counter() - before) * 1000)
                        volume += size(result)
                        complete += 1
                except ShowflowSafetyError:
                    raise
                except (ValueError, RuntimeError):
                    if browser._gate.blocked:
                        reject()
                    rows.append({"ok": False, "verified": complete})
                    break
                rows.append(
                    {
                        "ok": True,
                        "ready_ms": round((ready + (launch if index == 0 else 0)) * 1000, 2),
                        "verified": complete,
                        "response_bytes": volume,
                        "estimated_tokens": math.ceil(volume / 4),
                        "retries": browser._retries,
                    }
                )
    timings.sort()

    def quantile(q):
        return round(timings[math.ceil(q * len(timings)) - 1], 2) if timings else None

    return {
        "runtime": worker.runtime.split(" (")[0],
        "requested_runs": runs,
        "runs": rows,
        "successful": sum(r["ok"] for r in rows),
        "action_p50_ms": quantile(0.50),
        "action_p95_ms": quantile(0.95),
    }
