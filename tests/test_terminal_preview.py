"""Opt in to real VS Code + Bash with SHOWFLOW_TERMINAL_TEST=1."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from showflow import Recorder


@unittest.skipUnless(os.getenv("SHOWFLOW_TERMINAL_TEST") == "1", "Requires native VS Code and X11")
class TerminalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        example = Path(__file__).resolve().parents[1] / "examples/terminal/visits.py"
        with Recorder(project=cls.folder / "cli", fps=60) as rec:
            rec.open_editor(example)
            rec.open_terminal()
            cls.preview = rec.run("head -n 3 visits.csv")
            cls.missing = rec.run("python visits.py Sunday", check=False)
            cls.retry = rec.run("python visits.py Friday")
        cls.movie = rec.export(cls.folder / "terminal.mp4")
        if os.getenv("SHOWFLOW_TEST_OUTPUT"):
            rec.export(os.environ["SHOWFLOW_TEST_OUTPUT"])

    def test_csv_preview(self):
        self.assertEqual(self.preview.returncode, 0)
        self.assertEqual(self.preview.stdout.splitlines(), ["Day,Visits", "Monday,124", "Tuesday,188"])

    def test_missing_day(self):
        self.assertEqual(self.missing.returncode, 1)
        self.assertEqual(self.missing.stdout, "No data for Sunday. Try Monday to Friday.")

    def test_retry_in_same_shell(self):
        self.assertEqual(self.retry.returncode, 0)
        self.assertEqual(self.retry.stdout, "Friday: 210 visits")

    def test_video(self):
        probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,duration", "-of", "json", self.movie])
        stream = json.loads(probe)["streams"][0]
        self.assertEqual((stream["width"], stream["height"]), (2040, 976))
        self.assertEqual(stream["r_frame_rate"], "60/1")
        self.assertGreater(float(stream["duration"]), 5)

    def test_no_blackout_on_focus_or_typing(self):
        result = subprocess.run([
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(self.movie),
            "-vf", "scale=510:244,blackdetect=d=0.08:pix_th=0.03:pic_th=0.99",
            "-an", "-f", "null", "-"
        ], capture_output=True, text=True, check=True)
        self.assertNotIn("black_start:", result.stderr)
