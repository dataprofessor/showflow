"""Run against a private VS Code instance. Only trusted, local test fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from showflow import Recorder


@unittest.skipUnless(os.getenv("SHOWFLOW_TERMINAL_TEST") == "1", "Requires VS Code on Linux")
class ShellEdges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        if os.getenv("SHOWFLOW_EDGE_OUTPUT"):
            cls.addClassCleanup(lambda: cls.rec.export(os.environ["SHOWFLOW_EDGE_OUTPUT"]) if cls.rec.desktop.state == "finished" else None)
        cls.rec = cls.enterClassContext(Recorder(project=cls.root/"session", fps=60))
        cls.rec.open_editor(Path(__file__).resolve().parents[1]/"examples/terminal/visits.py")
        cls.rec.open_terminal()

    @classmethod
    def tearDownClass(cls):
        cls.doClassCleanups()

    def test_00_refocus_panel(self):
        self.rec.open_terminal()
        self.assertTrue(self.rec.desktop.field.evaluate("el => document.activeElement === el"))

    def test_01_blank_and_multiline(self):
        for cmd in ["   ", "echo a\necho b", "a\tb"]:
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                self.rec.run(cmd)

    def test_02_empty_output(self):
        self.assertEqual(self.rec.run("true").stdout, "")

    def test_03_repeated_commands(self):
        for n in [1, 2]:
            self.assertEqual(self.rec.run("echo $((++n))").stdout, str(n))

    def test_04_failure_then_success(self):
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.rec.run("false")
        self.assertEqual(error.exception.returncode, 1)
        self.assertEqual(self.rec.run("echo ready").stdout, "ready")

    def test_05_prompt_in_output(self):
        self.assertEqual(self.rec.run("echo '$'").stdout, "$")

    def test_06_scrollback(self):
        self.assertEqual(self.rec.run("seq 15").stdout.splitlines(), list(map(str, range(1,16))))

    def test_07_soft_wrap(self):
        self.assertEqual(self.rec.run("printf '%0200d\\n' 7").stdout, "0"*199+"7")

    def test_08_timeout_and_recovery(self):
        with self.assertRaises(TimeoutError):
            self.rec.run("sleep 8", timeout=.4)
        self.assertEqual(self.rec.run("echo recovered", timeout=2).stdout, "recovered")

    def test_09_pipes_and_quoting(self):
        self.assertEqual(self.rec.run("tail -n 1 visits.csv | cut -d, -f2").stdout, "210")

    def test_10_no_final_newline(self):
        self.assertEqual(self.rec.run("printf done").stdout, "done")

    def test_11_timeout_validation(self):
        for seconds in [0, -1, float("nan"), float("inf")]:
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                self.rec.run("true", timeout=seconds)

    def test_12_quoted_spaces(self):
        self.assertEqual(self.rec.run("echo 'a  b'").stdout, "a  b")
