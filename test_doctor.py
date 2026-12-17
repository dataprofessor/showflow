from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from showflow import doctor


class DoctorTests(unittest.TestCase):
    def diagnose(self, valid=False, browser_error=None):
        output = StringIO()
        with patch.object(doctor, "command", return_value="version"), \
             patch.object(doctor, "ffmpeg", return_value="ready"), \
             patch.object(doctor, "chromium", side_effect=browser_error), \
             patch.object(doctor, "kokoro"), \
             patch.object(doctor.stock_voice, "valid", return_value=valid), \
             patch.object(doctor.stock_voice, "download") as download, \
             redirect_stdout(output):
            status = doctor.run()
            download.assert_not_called()
        return status, output.getvalue()

    def test_optional_files(self):
        status, output = self.diagnose()
        self.assertEqual(status, 0)
        self.assertIn("showflow download", output)

    def test_missing_browser_continues_checks(self):
        status, output = self.diagnose(True, RuntimeError("Missing Chromium"))
        self.assertEqual(status, 1)
        self.assertIn("playwright install chromium", output)
        self.assertIn("checksums verified", output)

    def test_exact_encoder_and_filter(self):
        with patch.object(doctor, "command", return_value=" V..... libx264rgb test"):
            with self.assertRaisesRegex(RuntimeError, "libx264"):
                doctor.ffmpeg()
        with patch.object(doctor, "command", return_value=" V..... libx264 test"):
            with self.assertRaisesRegex(RuntimeError, "drawtext"):
                doctor.ffmpeg()

    def test_public_export_after_api_import(self):
        subprocess.run(
            [sys.executable, "-c",
             "from showflow.api import Narration; from showflow import export; assert callable(export)"],
            cwd=Path(__file__).resolve().parent.parent, check=True,
        )

    def test_doctor_import_without_playwright(self):
        subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.modules['playwright'] = None; from showflow.doctor import run"],
            cwd=Path(__file__).resolve().parent.parent, check=True,
        )
