"""Keep the recording snippets and the published examples in sync."""
import ast
from pathlib import Path
import re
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
        for guide in ("index.md", "GETTING_STARTED.md", "PYPI.md"):
            with self.subTest(guide=guide):
                text = (ROOT / "docs" / guide).read_text(encoding="utf-8")
                self.assertIn(f"```python\n{source.rstrip()}\n```", text)

    def test_complete_examples_match_their_guides(self):
        for name, guide in [("notebook", "tutorials/notebook"), ("compare_windows", "visual/layouts")]:
            script = (ROOT / f"examples/{name}.py").read_text(encoding="utf-8")
            text = (ROOT / f"docs/{guide}.md").read_text(encoding="utf-8")
            self.assertIn(f"```python\n{script.rstrip()}\n```", text)

    def test_feature_examples_use_packaged_imports(self):
        for page in (ROOT / "docs/features").glob("*.md"):
            blocks = re.findall(r"```python\n(.*?)```", page.read_text(encoding="utf-8"), re.S)
            for block in blocks:
                with self.subTest(page=page.name):
                    for node in ast.walk(ast.parse(block)):
                        if isinstance(node, ast.ImportFrom):
                            self.assertNotIn(node.module, {"export", "playwright_record"})

    def test_walkthrough_matches_plan(self):
        plan = (ROOT / "examples/plans/walkthrough.txt").read_text(encoding="utf-8")
        page = (ROOT / "docs/features/plans.md").read_text(encoding="utf-8")
        self.assertIn(plan.strip(), page)
