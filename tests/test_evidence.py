"""HTML fixtures in this module are local regression tests only."""
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from PIL import Image

import showflow as sf
from showflow.evidence import audit, Guard, origin
from showflow.quick import presets


class EvidenceTests(unittest.TestCase):
    def test_sources(self):
        for source in ("about:blank", "file:///example", "data:text/html,done",
                       "https://username:password@host/path", "javascript:void(0)"):
            with self.subTest(source=source), self.assertRaises(sf.CaptureError):
                origin(source)
        self.assertEqual(origin("https://host:444/private?t=secret#name"), "https://host:444")
        with self.assertRaises(ValueError):
            sf.Recorder(authenticity="off")

    def test_agent_does_not_substitute_a_csv_lesson(self):
        with self.assertRaisesRegex(ValueError, "verified lesson"):
            sf.Agent().record("Build a Streamlit calendar app", output="calendar.mp4")

    def test_unverified_click(self):
        guard = Guard("strict")
        guard.events.append(dict(action="click", outcome=None))
        with self.assertRaises(sf.CaptureError):
            guard.require_result()
        self.assertTrue(guard.failed)

    def test_blank_static_and_modified(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "capture").mkdir()
            for blank in (False, True):
                image = Image.new("RGB", (64, 64), "white")
                if not blank:
                    image.paste("black", (0, 0, 20, 20))
                sample = root / "sample.jpg"
                image.save(sample)
                key = hashlib.sha256(sample.read_bytes()).hexdigest()
                frame = sample.rename(root / "capture" / (key + ".jpg"))
                info = dict(fps=30, scenes=[dict(runs=[[180, key, None]])])
                if blank:
                    with self.assertRaisesRegex(sf.CaptureError, "blank"):
                        audit(root, info)
                else:
                    self.assertIn("static", audit(root, info)[0])
                frame.write_bytes(b"changed")
                with self.assertRaisesRegex(sf.CaptureError, "modified"):
                    audit(root, info)

    def test_presets(self):
        self.assertEqual(set(presets()), {"minimal", "dataprofessor", "product",
                                          "tutorial", "social", "developer"})
        with self.assertRaises(ValueError), sf.record("invalid.mp4", preset="unknown"):
            self.fail("Invalid preset started recording")

    def test_terminal_expectation_requires_transcript(self):
        from types import SimpleNamespace
        rec = sf.Recorder()
        rec.active = True
        rec.desktop = SimpleNamespace(field=True, command=lambda *a, **kw:
                                      SimpleNamespace(returncode=0, stdout="actual"))
        with self.assertRaises(sf.CaptureError):
            rec.run("command", expect_output="invented")
        self.assertTrue(rec.guard.failed)
        with self.assertRaises(TypeError):
            rec.run("command", output="invented")

    def test_browser(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "index.html").write_text(
                '<title>Test</title><button>Nothing</button><a href="/ok.html">Next</a>'
                '<button onclick="setTimeout(() => this.textContent=42, 250)">Update</button>')
            (root / "ok.html").write_text("<h1>Result</h1><p>Result</p>")
            (root / "error.html").write_text("<h1>Page not found</h1>")
            server = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a:
                                         SimpleHTTPRequestHandler(*a, directory=folder))
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/"
            opts = dict(resolution="1080p", fps=30, quality="fast", preset="minimal")
            for case in ("404", "error.html", "wrong", "mock", "noop", "missing", "inject",
                             "same_path", "unchanged", "existing_text"):
                path = root / (case + ".mp4")
                with self.subTest(case=case):
                    with self.assertRaises((sf.CaptureError, sf.record.StaleTarget)):
                        with sf.record(path, **opts) as rec:
                            rec.page.set_default_timeout(1500)
                            if case == "mock":
                                rec.page.route(url, lambda route: route.fulfill(
                                    content_type="text/html", body="<h1>Invented</h1>"))
                            rec.open(url + (case if case in ("404", "error.html") else ""), hold=.1)
                            if case == "inject":
                                rec.page.set_content("<p>Invented</p>")
                            if case == "missing":
                                rec.click("Missing")
                            if case == "wrong":
                                rec.expect_text("Invented success", timeout=100)
                            if case == "same_path":
                                rec.click("Nothing", path="/", hold=.1)
                            if case == "unchanged":
                                rec.click("Nothing", expect="button:first-of-type", hold=.1)
                            if case == "existing_text":
                                rec.click("Nothing", hold=.1)
                                rec.expect_text("Nothing")
                            if case == "noop":
                                rec.click("Nothing", hold=.1)
                    self.assertFalse(path.exists())
                    self.assertFalse(path.with_suffix(".provenance.json").exists())
            path = root / "success.mp4"
            with sf.record(path, provenance=True, **opts) as rec:
                rec.open(url + "?private=secret", hold=.1)
                rec.click("Update", expect="button:last-of-type", hold=.1)
                self.assertEqual(rec.page.locator("button:last-of-type").inner_text(), "42")
                rec.click("Next", path="/ok.html", hold=.2)
                rec.expect_text("Result")
            data = path.with_suffix(".provenance.json").read_text()
            self.assertNotIn("secret", data)
            self.assertEqual(json.loads(data)["output_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(rec.validate()["events"][-1]["outcome"], "text in viewport")
            original = rec.project.root / "project.json"
            before = original.read_bytes()
            updated = rec.project.replace_scene(1, rec.project, source_scene=2, output=root/"redo")
            info = json.loads((updated.root/"project.json").read_text())
            self.assertEqual(info["scenes"][0], json.loads(before)["scenes"][1])
            self.assertEqual(info["evidence"]["events"][0]["replacement_source_scene"], 2)
            self.assertEqual({p.stem for p in (updated.root/"capture").glob("*.jpg")},
                             {key for scene in info["scenes"][1:] for _, key, _ in scene["runs"]})
            with self.assertRaises(FileExistsError):
                rec.project.replace_scene(1, updated, output=updated.root)
            self.assertEqual(original.read_bytes(), before)
