from os import environ
from showflow import record_desktop
from xfce_session import terminal

# Xfce Terminal fills the private display, with no outer wallpaper.
with terminal() as run:
    with record_desktop("terminal.mp4", display=environ["DISPLAY"], fps=30):
        for command, expected in [
            ("python visits.py Sunday", 1),
            ("cat visits.csv", 0),
            ("python visits.py Friday", 0),
        ]:
            if run(command) != expected:
                raise RuntimeError(f"Unexpected exit status for {command}")
