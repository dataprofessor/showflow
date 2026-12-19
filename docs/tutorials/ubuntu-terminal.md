# Record Ubuntu GNOME Terminal

Run the same lookup in Bash on Ubuntu 24.04 with the Noble Numbat wallpaper.

![Run the same lookup in Bash on Ubuntu 24.04 with the Noble Numbat wallpaper.](../media/ubuntu-terminal.gif)

[Python instructions](#python-instructions) · [Agent prompt](#agent-prompt) · [Recording notes](#recording-notes)

## Agent prompt

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/terminal/ubuntu.py on Ubuntu 24.04 with a private X11 display.
Record real Bash commands in GNOME Terminal over the default Noble Numbat
wallpaper. Show the Sunday error, list visits.csv and retry with Friday. Use
examples/to_gif.py and check that the toolbar icons render and Friday shows
210 visits. Return ubuntu-terminal.mp4 and a looping ubuntu-terminal.gif.
```

## Setup

Follow [Installation](../GETTING_STARTED.md#installation). Clone the example scripts if you don't have a checkout yet.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Python instructions

**1. Prepare Ubuntu 24.04 LTS.** Follow [Installation](../GETTING_STARTED.md#installation) and run these commands from the repository root. The [session helper](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/gnome_session.py) starts a separate 1280 × 720 display with its own settings.

```sh
sudo apt update
sudo apt install gnome-terminal mutter yaru-theme-gtk yaru-theme-icon fonts-ubuntu \
  ubuntu-wallpapers ubuntu-wallpapers-noble librsvg2-common xvfb xauth dbus-x11 libgl1-mesa-dri
python -m pip install python-xlib
```

**2. Record the session.** The [script](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/ubuntu.py) checks the exit status of each command. The Sunday query fails because the [CSV](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/visits.csv) only contains weekdays. To try another wallpaper, change `background` to a local image path.

```python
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
```

**3. Run the script and export the GIF.** Check that the final query prints `Friday: 210 visits`.

```sh
python examples/terminal/ubuntu.py
python examples/to_gif.py ubuntu-terminal.mp4
```

## Recording notes

Showflow recorded GNOME Terminal and Ubuntu’s default Noble Numbat wallpaper together on a private X11 display. Mutter manages the window and Yaru styles the controls. The demo uses a short Bash prompt and 19 pt Ubuntu Mono for readability.
