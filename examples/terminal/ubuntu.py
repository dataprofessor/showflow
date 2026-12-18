from os import environ
from showflow import record_desktop
from gnome_session import terminal

with terminal(background="/usr/share/backgrounds/warty-final-ubuntu.png") as run:
    with record_desktop("ubuntu-terminal.mp4", display=environ["DISPLAY"], fps=30):
        for command, expected in [
            ("python3 visits.py Sunday", 1),
            ("cat visits.csv", 0),
            ("python3 visits.py Friday", 0),
        ]:
            if run(command) != expected:
                raise RuntimeError(f"Unexpected exit status for {command}")
