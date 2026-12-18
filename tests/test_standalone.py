import os
from pathlib import Path
import tempfile
import unittest

from showflow import Recorder


@unittest.skipUnless(os.getenv("SHOWFLOW_TERMINAL_TEST") == "1", "Requires GTK/VTE and Xvfb")
class StandaloneTerminal(unittest.TestCase):
    def exercise(self, shell):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with Recorder(project=root/"test") as rec:
                rec.open_terminal(shell=shell)
                self.assertEqual(rec.run('echo "Hello world"').stdout, 'Hello world')
                self.assertEqual(rec.run("false", check=False).returncode, 1)
                with self.assertRaises(TimeoutError):
                    rec.run('sleep 8', timeout=.5)
                self.assertEqual(rec.run('echo ready').stdout, 'ready')
            self.assertGreater(rec.export(root/'take.mp4').stat().st_size, 1000)

    def test_zsh(self):
        self.exercise('zsh')

    def test_bash(self):
        self.exercise('bash')
