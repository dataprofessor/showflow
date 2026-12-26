# Record Apple Terminal

Diagnose a missing day with zsh on macOS 15 or later. Use Showflow 0.1.10 or later. See [setup](#setup) below.

**Requirements** · macOS 15+, Xcode Command Line Tools and Screen Recording permission. [Install Showflow](../GETTING_STARTED.md#installation) first.

![Apple Terminal runs a weekday lookup on macOS.](../media/mac-terminal.gif)

[Agent prompt](#agent-prompt) · [Setup](#setup) · [Python instructions](#python-instructions) · [Check the result](#check-the-result)

## Agent prompt

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow. On
macOS 15 or later, run mac.py from examples/terminal to record a dedicated
Apple Terminal window using zsh. Show the failed Sunday lookup, inspect
visits.csv and retry with Friday. Frame the recording with frame_terminal.py
using a Sequoia wallpaper I supply. Ask for the image if missing. Convert
mac-demo.mp4 with examples/to_gif.py. Check that Friday shows 210 visits and
return mac-demo.mp4 and mac-demo.gif.
```

## Setup

Use an existing Showflow checkout or clone the example scripts once.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Python instructions

**1. Prepare a Mac.** Use macOS 15 or later with Xcode Command Line Tools, Python 3.11–3.13, and [FFmpeg](../GETTING_STARTED.md#install-ffmpeg). Allow Screen Recording for the launching app in System Settings if prompted.

```sh
python -m pip install "showflow>=0.1.10"
python -m playwright install chromium
cd examples/terminal
```

The GIF uses macOS 26. For a similar look, choose Dark appearance and set the default Terminal profile to 15 pt Menlo, white text on charcoal, and 104 columns by 24 rows. The [demo recording setup](../desktop-setup.md#macos) uses a Python virtual environment and a short zsh prompt.

**2. Run the [example](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/mac.py).** Showflow opens a dedicated Apple Terminal window. ScreenCaptureKit records that window while zsh runs the queries in the current directory. Leave the window open until export finishes.

```python
"""Run from examples/terminal on macOS 15+."""
import sys
from showflow import Recorder

if sys.platform != "darwin":
    raise SystemExit("This example requires Apple Terminal on macOS.")

with Recorder(environment="macos", fps=30) as rec:
    rec.open_terminal(shell="zsh")
    missing = rec.run("python3 visits.py Sunday", check=False)
    assert missing.returncode == 1 and "No data for Sunday" in missing.stdout
    rec.run("cat visits.csv")
    result = rec.run("python3 visits.py Friday")
    assert result.stdout.strip() == "Friday: 210 visits", repr(result.stdout)
rec.export("mac-terminal.mp4")
```

```sh
python mac.py
```

**3. Add a wallpaper and export.** The [framing helper](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/frame_terminal.py) adds the wallpaper and shadow after capture. This GIF uses the macOS Sequoia wallpaper. Supply your own local JPEG or PNG in place of the example path. The wallpaper file is not bundled.

```sh
python frame_terminal.py mac-terminal.mp4 mac-demo.mp4 --background "$HOME/Pictures/Sequoia.jpg" --trim 0.87
python ../to_gif.py mac-demo.mp4
```

To keep the window alone, run `python ../to_gif.py mac-terminal.mp4 --hold 2` instead. Adjust the startup trim to suit your recording.

## Check the result

Open `mac-demo.mp4` and `mac-demo.gif`. Check that the Friday query returns 210 visits.

## Recording notes

ScreenCaptureKit recorded the Apple Terminal window on macOS 26. We tinted the title bar slightly and made the close button solid red before adding the Sequoia wallpaper and shadow. You can use your own wallpaper or export the window alone.

**Next** · [Compare keyboard sounds](../visual/audio.md) · [All tutorials](index.md)
