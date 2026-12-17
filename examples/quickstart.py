from pathlib import Path
from showflow import Recorder

page = Path(__file__).with_name("visits.html")
with Recorder(resolution="1080p", fps=30) as rec:
    rec.page.set_content(page.read_text(encoding="utf-8"))
    rec.show("Weekly visits")
    rec.click("This week")
    rec.click("Compare")
rec.export("visits.mp4")
