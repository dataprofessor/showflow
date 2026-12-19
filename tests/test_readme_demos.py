"""Keep the recording snippets and the published examples in sync."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ReadmeDemos(unittest.TestCase):
    def test_recording_scripts_match_readme_and_tutorials(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        tutorials = {
            "live/capture_desktop": "streamlit",
            "live/package": "package",
            "live/installation": "installation",
            "terminal/mac": "mac-terminal",
            "terminal/ubuntu": "ubuntu-terminal",
            "terminal/cli": "terminal",
        }
        for name in ("quickstart", *tutorials):
            with self.subTest(name=name):
                page = readme
                if name in tutorials:
                    slug = tutorials[name]
                    url = f"https://dataprofessor.github.io/showflow/tutorials/{slug}/"
                    self.assertIn(f"[Make this GIF →]({url})", readme)
                    page = (ROOT / "docs/tutorials" / f"{slug}.md").read_text(encoding="utf-8")
                source = (ROOT / "examples" / f"{name}.py").read_text(encoding="utf-8")
                self.assertIn(f"```python\n{source.rstrip()}\n```", page)

    def test_quickstart_matches_installation_guides(self):
        source = (ROOT / "examples/quickstart.py").read_text(encoding="utf-8")
        for guide in ("GETTING_STARTED.md", "PYPI.md"):
            with self.subTest(guide=guide):
                text = (ROOT / "docs" / guide).read_text(encoding="utf-8")
                self.assertIn(f"```python\n{source.rstrip()}\n```", text)
