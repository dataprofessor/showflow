"""Keep the recording snippets and the published examples in sync."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ReadmeDemos(unittest.TestCase):
    def test_recording_scripts_match_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for name in ("quickstart", "live/package", "live/installation", "live/capture_desktop",
                     "terminal/mac", "terminal/ubuntu", "terminal/cli"):
            with self.subTest(name=name):
                source = (ROOT / "examples" / f"{name}.py").read_text(encoding="utf-8")
                self.assertIn(f"```python\n{source.rstrip()}\n```", readme)

    def test_quickstart_matches_installation_guides(self):
        source = (ROOT / "examples/quickstart.py").read_text(encoding="utf-8")
        for guide in ("GETTING_STARTED.md", "PYPI.md"):
            with self.subTest(guide=guide):
                text = (ROOT / "docs" / guide).read_text(encoding="utf-8")
                self.assertIn(f"```python\n{source.rstrip()}\n```", text)
