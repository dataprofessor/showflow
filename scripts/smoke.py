"""Run from a clean directory containing the installed wheel and its PyPI guide."""
from pathlib import Path
import json
import re
import subprocess
import sys

from playwright.sync_api import sync_playwright
import showflow
from showflow import Recorder, Narration
from showflow.browser_runtime import launch_checked

assert Path(showflow.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
from showflow import skill
assert "showflow-record" in skill.list_skills()
assert skill.read("showflow-record").startswith("---")
assert "showflow-record" in subprocess.check_output(["showflow", "skill"], text=True)
assert "showflow-record" in subprocess.check_output(["showflow", "skills", "--list"], text=True)
assert "references" in subprocess.check_output(
    ["showflow", "skills", "--show", "showflow-record", "--full"], text=True)
assert skill.install("offline-skills")
assert not skill.install("offline-skills")
examples = re.findall(r"```python\n(.*?)```", Path("PYPI.md").read_text(encoding="utf-8"), re.S)
assert len(examples) == 2
exec(examples[0])
exec(examples[1])
rec.export("heart.mp4", narration=Narration(voice="af_heart"), pacing="adaptive")
with sync_playwright() as pw:
    browser, detail = launch_checked(pw)
    print(detail)
    page = browser.new_page(viewport={"width": 900, "height": 600})
    page.set_content("<button onclick=\"this.textContent='Done'\">Run</button>")
    with Recorder(page=page, authenticity="fixture", resolution="1080p", fps=30, captions=True) as wrapper:
        with wrapper.scene(caption="Run `st.slider`"):
            page.get_by_role("button").click()
    assert page.viewport_size["width"] == 900 and page.inner_text("button") == "Done"
    browser.close()
wrapper.export("wrapped.mp4")
for name in ("tutorial.mp4", "spoken.mp4", "heart.mp4", "wrapped.mp4"):
    streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-of", "json",
        "-show_entries", "stream=codec_type,duration", name]))["streams"]
    assert any(s["codec_type"] == "video" and float(s["duration"]) > 0 for s in streams)
    assert any(s["codec_type"] == "audio" for s in streams) == (name in ("spoken.mp4", "heart.mp4"))
