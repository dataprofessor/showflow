import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from showflow import record_desktop


class DesktopCaptureTests(unittest.TestCase):
    def test_validates_before_recording(self):
        for args in ({"display": ""}, {"display": "host:2"}, {"fps": 24},
                     {"scale": 0}, {"scale": 2}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                with record_desktop("take.mp4", **({"display": ":5"} | args)):
                    self.fail("Invalid settings reached recording")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "existing.mp4"
            path.touch()
            with self.assertRaises(FileExistsError), record_desktop(path, display=":5"):
                self.fail("Would overwrite an existing recording")

    @patch("select.select", return_value=([1], [], []))
    @patch("showflow.desktop.subprocess.Popen")
    def test_capture_and_cleanup(self, popen, select):
        video = popen.return_value.__enter__.return_value
        video.returncode = 0
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "take.mp4"
            video.stdout = io.BytesIO(b"frame=1\n")
            with record_desktop(path, display=":42", scale=.5) as output:
                self.assertEqual(output, path)
                self.assertIn(":42", popen.call_args.args[0])
            video.stdin.write.assert_called_once_with(b"q")
            video.stdout = io.BytesIO()
            with self.assertRaises(RuntimeError), record_desktop(path, display=":42"):
                self.fail("Actions ran before the first frame")
