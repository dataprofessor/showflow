import unittest
from unittest.mock import Mock, patch

from showflow import Browser, Cursor, Recorder


class EnvironmentTests(unittest.TestCase):
    def test_default(self):
        rec = Recorder()
        self.assertEqual(rec.environment, 'macos')
        self.assertEqual(rec.plan['os'], 'mac')
        self.assertEqual(rec.plan['cursor_style'], 'mac')

    def test_legacy(self):
        rec = Recorder(browser=Browser(os="ubuntu"))
        self.assertEqual(rec.environment, "ubuntu")
        self.assertEqual(rec.plan["cursor_style"], "ubuntu")

    def test_explicit_environment_and_cursor(self):
        rec = Recorder(environment="ubuntu", browser=Browser(os="macos"), cursor=Cursor(style="mac"))
        self.assertEqual(rec.plan["os"], "ubuntu")
        self.assertEqual(rec.plan["cursor_style"], "mac")

    def test_incompatible(self):
        with self.assertRaises(ValueError):
            Recorder(environment="ubuntu", browser=Browser(name="safari"))
        with self.assertRaises(ValueError):
            Recorder(environment="unknown")

    def test_shell_defaults_and_overrides(self):
        for env, shell, expected in [('ubuntu', None, 'bash'), ('macos', None, 'zsh'),
                                      ('ubuntu', 'zsh', 'zsh'), ('macos', 'bash', 'bash')]:
            with self.subTest(environment=env, shell=shell), patch('showflow.studio.Studio') as studio:
                rec = Recorder(environment=env)
                rec.active = True
                rec.writer = Mock(shots=[])
                rec._pw = Mock()
                rec.open_terminal(shell=shell)
                self.assertEqual(studio.call_args.args[-1], env)
                studio.return_value.standalone.assert_called_once_with(expected)
