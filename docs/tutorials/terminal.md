# Record Debian Xfce Terminal

Use Bash on Debian 13 to find the available weekdays and retry the query.

**Requirements** · Debian 13 with Xfce Terminal and X11. [Install Showflow](../GETTING_STARTED.md#installation) first.

![Use Bash on Debian 13 to find the available weekdays and retry the query.](../media/terminal.gif)

[Agent prompt](#agent-prompt) · [Setup](#setup) · [Python instructions](#python-instructions) · [Check the result](#check-the-result)

## Agent prompt

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/terminal/cli.py on Debian 13 with a private X11 display. Record
Bash in a floating Xfce Terminal window over the blue Xfce wallpaper. Show
the Sunday error, inspect visits.csv and retry with Friday. Use
examples/to_gif.py and check that the window controls and Friday result of
210 visits are visible. Return terminal.mp4 and a looping terminal.gif.
```

## Setup

Use an existing Showflow checkout or clone the example scripts once.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Python instructions

**1. Set up Xfce Terminal.** After [Installation](../GETTING_STARTED.md#installation), run these commands on Debian or Ubuntu. The [session helper](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/xfce_session.py) opens Xfce Terminal on a private 1280 × 720 display. The demo uses Xfce Terminal 1.1.4 and Xfwm4 4.20.0 with the `Default-hdpi` theme.

```sh
sudo apt install xfce4-terminal xfwm4 xfconf xfdesktop4-data xvfb xauth dbus-daemon libxtst6 fonts-dejavu-core
python -m pip install python-xlib
```

**2. Record the diagnosis.** Run the [script](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/cli.py) from the repository root. The first [query](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/visits.py) fails because [the CSV](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/visits.csv) covers weekdays only. The script checks each exit status, prints the file, and retries with Friday.

```python
from os import environ
from showflow import record_desktop
from xfce_session import terminal

with terminal(background="/usr/share/backgrounds/xfce/xfce-blue.jpg") as run:
    with record_desktop("terminal.mp4", display=environ["DISPLAY"], fps=30):
        for command, expected in [
            ("python visits.py Sunday", 1),
            ("cat visits.csv", 0),
            ("python visits.py Friday", 0),
        ]:
            if run(command) != expected:
                raise RuntimeError(f"Unexpected exit status for {command}")
```

```sh
python examples/terminal/cli.py
```

**3. Convert the recording.** To change the wallpaper, set `background` to a local JPEG or PNG before running the script. The GIF includes the entire desktop.

```sh
python examples/to_gif.py terminal.mp4
```

Open `terminal.gif` and check that the last command prints `Friday: 210 visits`.

## Check the result

Open `terminal.mp4` and `terminal.gif`. Check that the failed Sunday query leads to 210 visits on Friday.

## Recording notes

Showflow recorded Xfce Terminal and Xfce’s blue wallpaper together on Debian 13 (Trixie). Xfwm4 drew the title bar, window controls and shadow during capture.

**Next** · [Compare the Ubuntu workflow](ubuntu-terminal.md) · [All tutorials](index.md)
