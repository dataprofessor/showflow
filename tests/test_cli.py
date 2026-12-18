from contextlib import redirect_stdout
from io import StringIO
import unittest

from showflow.cli import COMMANDS, main


class CommandTests(unittest.TestCase):
    def test_command_help(self):
        for command in COMMANDS:
            with self.subTest(command=command), redirect_stdout(StringIO()) as output:
                with self.assertRaises(SystemExit) as result:
                    main([command, "--help"])
                self.assertEqual(result.exception.code, 0)
                self.assertIn("showflow " + command, output.getvalue())
