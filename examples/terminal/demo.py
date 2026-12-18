from pathlib import Path
from showflow import Recorder

with Recorder(fps=60) as rec:
    rec.open_editor(Path(__file__).with_name("visits.py"))
    rec.open_terminal()
    rec.run("head -n 3 visits.csv")
    rec.run("python visits.py Sunday", check=False)
    rec.run("python visits.py Friday")

rec.export("terminal.mp4")
