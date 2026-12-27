"""Panel state decisions and a real, opt-in VS Code recording."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from showflow import Recorder, skill
from showflow.integrated import reveal


class Panel(unittest.TestCase):
    def test_skill(self):
        guide = skill.read("showflow-record")
        self.assertIn("Toggle Panel", guide)
        self.assertIn("verify focus before typing", guide)

    def test_click_only_missing_controls(self):
        for opened, active, expected in [
            (False, True, ["toggle"]), (False, False, ["toggle", "tab"]),
            (True, True, []), (True, False, ["tab"]),
        ]:
            with self.subTest(opened=opened, active=active):
                page, panel, toggle, screen, tab = (Mock() for _ in range(5))
                page.locator.side_effect = lambda sel: Mock(first=panel if ".panel:" in sel else toggle)
                panel.is_visible.return_value = opened
                screen.is_visible.return_value = active
                panel.locator.side_effect = lambda sel: Mock(first=screen) if 'xterm' in sel else tabs
                tabs = Mock()
                tabs.filter.return_value.first = tab
                tab.is_visible.return_value = True
                tab.get_attribute.return_value = "true" if active else "false"
                clicks = []
                with patch("showflow.integrated.point", side_effect={toggle:"toggle", tab:"tab"}.__getitem__):
                    result = reveal(page, lambda target, *_: clicks.append(target))
                self.assertIs(result, screen)
                self.assertEqual(clicks, expected)

    @unittest.skipUnless(os.getenv("SHOWFLOW_TERMINAL_TEST") == "1", "Linux VS Code")
    def test_named_editor_reuses_panel(self):
        source = Path(__file__).resolve().parents[1]/"examples/terminal/visits.py"
        with tempfile.TemporaryDirectory() as tmp, Recorder(
            Path(tmp)/"panel", backend="auto", resolution="1080p", fps=30
        ) as rec:
            rec.open_editor(source, window="code")
            editor = rec._native()
            panel = editor.page.locator(".part.panel:visible")
            self.assertEqual(panel.count(), 0)
            rec.open_terminal()
            self.assertEqual(panel.count(), 1)
            rec.open_terminal()
            self.assertEqual(panel.count(), 1)
            panel.locator('[role="tab"]').filter(has_text="Output").first.click()
            rec.open_terminal()
            self.assertEqual(rec.run("echo ready").stdout, "ready")
