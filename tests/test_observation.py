"""Local fixtures for automated checks only."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import sync_playwright

import showflow as sf
from showflow.director import Tools
from showflow.feedback import StaleTarget
from showflow.local_mcp import Jobs
from showflow.observation import changed, outcomes, wait_stable
from showflow.planning import target_for, validate_plan


class ObservationTests(unittest.TestCase):
    def test_delta(self):
        a = Image.new("RGB", (60, 90))
        b = a.copy()
        self.assertIsNone(changed(a, b))
        b.putpixel((19, 27), (0, 0, 3))
        self.assertEqual(changed(a, b), (19, 27, 20, 28))
        self.assertIsNone(changed(a, b, 5))
        self.assertEqual(changed(a, b.resize((55, 55))), (0, 0, 55, 55))

    def test_evidence(self):
        evidence = {
            "authenticity": "strict",
            "events": [
                {"action": "show"},
                {"action": "click", "outcome": "URL changed"},
                {"action": "click", "outcome": "text in viewport"},
                {"action": "command", "exit_code": 0},
                {"action": "command", "output_checked": True},
            ],
        }
        self.assertEqual(
            [r["status"] for r in outcomes(evidence)],
            ["captured", "inconclusive", "verified", "inconclusive", "verified"],
        )
        evidence["authenticity"] = "fixture"
        self.assertTrue(all(r["status"] == "inconclusive" for r in outcomes(evidence)))

    def test_preflight_policy(self):
        valid = {"url": "https://docs.python.org/3/", "steps": []}
        for step in (
            {"action": "click", "target": "a", "path": "//elsewhere"},
            {"action": "click", "target": "a", "path": "/delete"},
            {"action": "click", "target": "button"},
            {"action": "fill", "target": "input"},
            {"action": "show", "target": "input", "value": "hidden"},
        ):
            with self.assertRaises(ValueError):
                validate_plan(dict(valid, steps=[step]))
        with self.assertRaises(ValueError):
            validate_plan(dict(valid, url="file:///tmp"))
        with self.assertRaises(ValueError):
            sf.Recorder(exclude_apps=["private"])

    def test_rehearsal(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("showflow.planning.preflight") as probe,
        ):
            with sf.record(Path(d) / "x.mp4", dry_run=True) as draft:
                draft.open("https://docs.python.org/3/")
                draft.click("Tutorial", path="/3/tutorial/index.html")
            validate_plan(draft.plan)
            probe.assert_called_once_with(draft.plan)
            self.assertEqual(list(Path(d).iterdir()), [])
            jobs = Jobs({}, Path(d))
            with self.assertRaises(ValueError):
                jobs.status("../")

    def test_replaced_node_busy_page_and_privacy(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page()
            page.set_content("<main><button>Open</button></main>")
            tools = Tools(page, None)
            item = tools.scan()["items"][0]
            self.assertEqual(item["region"], "main")
            page.locator("button").evaluate("e=>e.replaceWith(e.cloneNode(true))")
            with self.assertRaises(StaleTarget):
                tools.resolve(item["id"])
            page.locator("button").evaluate(
                "e=>e.setAttribute('data-showflow-private','')"
            )
            with self.assertRaises(ValueError):
                target_for(page, {"action": "show", "target": "button"})
            page.locator("main").evaluate("e=>e.setAttribute('aria-busy','true')")
            self.assertFalse(wait_stable(page, timeout=500, quiet=80)["stable"])
            page.locator("main").evaluate("e=>e.removeAttribute('aria-busy')")
            self.assertTrue(
                wait_stable(page, timeout=4000, region=(0, 0, 200, 80))["stable"]
            )
            browser.close()


class WorkerTests(unittest.TestCase):
    def test_worker_status_and_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            jobs = Jobs({}, Path(directory))
            with patch("showflow.local_mcp.subprocess.Popen") as popen:
                proc = popen.return_value
                proc.poll.return_value = None
                job = jobs.start("record", plan={})["job"]
                with self.assertRaises(ValueError):
                    jobs.start("record", plan={})
                with self.assertRaises(ValueError):
                    jobs.recording(job)
                (Path(directory)/job/"paused").touch()
                self.assertEqual(jobs.status(job)["state"], "paused")
                with patch("showflow.local_mcp.os.killpg", create=True):
                    self.assertEqual(jobs.stop(job)["state"], "stopped")
                with self.assertRaises(ValueError):
                    jobs.recording(job)
