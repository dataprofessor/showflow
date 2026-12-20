import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
from showflow import Recorder
from showflow.visual_review import _check


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "movie.mp4"
        self.path.write_bytes(b"fixture")
        self.rec = Recorder()
        self.rec._report = dict(capture_method="playwright", authenticity="fixture",
                                events=[dict(action="show"), dict(action="click")], warnings=[])
        self.stats = dict(scene_timing=[dict(start=.5, end=2, scene=2),
                                        dict(start=2, end=3, scene=1)])
        self.rec._remember(self.path, self.stats)
        self.rec._expectations = {2: ["result title"]}
        buf = BytesIO()
        frame = Image.new("RGB", (32, 32), "white")
        frame.paste("black", (0, 0, 16, 16))
        frame.save(buf, "PNG")
        sample = patch("showflow.visual_review._sample", return_value=buf.getvalue())
        self.sample = sample.start()
        self.addCleanup(sample.stop)

    def test_output_order_and_privacy(self):
        with patch("showflow.visual_review.shutil.which", return_value="tesseract"), \
             patch("showflow.visual_review._run", return_value=b"Result Title\nprivate@example.com"):
            report = self.rec.review(expected={2: "missing secret"})
        self.assertEqual(report.scenes[0]["action"], "click")
        self.assertEqual(report.scenes[0]["visual_check"], "Text match")
        self.assertEqual(report.scenes[1]["visual_check"], "Expected text not confirmed")
        self.assertTrue(report.recommendations)
        self.assertEqual(self.sample.call_args_list[0].args[1], 1.65)
        html = report.save(self.path.with_suffix(".html")).read_text()
        data = report.save(self.path.with_suffix(".json")).read_text()
        self.assertNotIn("private@example.com", html + data)
        self.assertNotIn("missing secret", html + data)
        self.assertIn("data:image/jpeg", html)
        self.assertNotIn("data:image", data)
        self.assertEqual(json.loads(data)["issues"], report.issues)
        with self.assertRaises(FileExistsError):
            report.save(self.path.with_suffix(".html"))

    def test_unavailable_and_conflicting_text(self):
        report = self.rec.review(ocr=False)
        self.assertIn("Text check unavailable", report.issues[0])
        self.assertEqual(report.scenes[1]["visual_check"], "No text assertion")
        self.rec._remember(self.path, dict(self.stats, review_captions={1:"The result title"}))
        with patch("showflow.visual_review._check", return_value="Text match"):
            self.assertIn("caption", self.rec.review().issues[0])

    def test_changed_and_invalid(self):
        with self.assertRaises(RuntimeError):
            Recorder().review()
        for invalid in ({0: "invalid"}, {3: "bad"}, {1: ""}, "text"):
            with self.assertRaises(ValueError):
                self.rec.review(expected=invalid)
        self.path.write_bytes(b"other movie")
        with self.assertRaises(ValueError):
            self.rec.review()

    def test_word_boundaries(self):
        with patch("showflow.visual_review._run", return_value=b"Unsuccessful"):
            self.assertEqual(_check(b"", ["successful"], "tesseract"), "Expected text not confirmed")
