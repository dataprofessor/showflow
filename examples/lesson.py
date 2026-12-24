"""Use an explicit series configuration and export accessible text tracks."""
from pathlib import Path

import showflow as sf

settings = Path(__file__).with_name("showflow.toml")
with sf.record("lesson.mp4", config=settings, sync="action", subtitles=["srt", "vtt"]) as rec:
    rec.open("https://docs.python.org/3/", ready_selector="h1",
             caption={"heading": "Explore Python", "text": "Start on the documentation home page."})
    rec.click("Tutorial", path="/3/tutorial/index.html",
              caption={"heading": "Open the tutorial", "text": "Find a chapter in the table of contents."})
