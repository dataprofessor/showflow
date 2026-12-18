"""Routing checks. Real window capture runs separately on macOS."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from showflow.studio import Studio


class AppleTerminalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.studio = Studio(None, Path(tmp.name), 30)
        self.addCleanup(self.studio.stack.close)

    @patch("showflow.studio.sys.platform", "darwin")
    def test_native_capture_lifecycle(self):
        with patch("showflow._apple_terminal.capture") as capture:
            self.studio.standalone("zsh")
            capture.assert_called_once_with(self.studio)
            capture.return_value.__enter__.assert_called_once()
            self.studio.close(None, None, None)
            capture.return_value.__exit__.assert_called_once()
            self.assertEqual(self.studio.state, "finished")

    @patch("showflow.studio.sys.platform", "darwin")
    def test_wrong_environment_fails_before_launch(self):
        self.studio.environment = "ubuntu"
        with self.assertRaisesRegex(ValueError, "macos"):
            self.studio.standalone("zsh")

    @patch("showflow.studio.sys.platform", "darwin")
    def test_unsupported_shell_fails_before_launch(self):
        with self.assertRaisesRegex(ValueError, "zsh"):
            self.studio.standalone("bash")
