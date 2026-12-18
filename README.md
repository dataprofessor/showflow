# Showflow

**Record browser and desktop demos with Python.** Turn Playwright actions into editable tutorials or capture multiple windows together.

## Showflow in action

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from orange to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

Showflow records VS Code and Chrome together. Saving a new color in [app.py](examples/live/app.py) triggers a Streamlit rerun, then the pointer reveals Thursday’s and Friday’s totals.

## Use cases

### Share your product

- **Product demos** — Show how a feature works, like [comparing weekly visits on a dashboard](examples/quickstart.py).
- **Animated GIFs** — Use the [FFmpeg example](docs/GETTING_STARTED.md#how-the-readme-gif-was-made) to turn a short Showflow recording into a looping GIF for blog posts, webpages, or social media posts.

### Teach a workflow

- **Onboarding** — Guide new users through setup with a [captioned tour of the Streamlit docs](examples/plans/walkthrough.txt).
- **Coding tutorials** — Show a [VS Code edit and the resulting Streamlit chart](examples/live/capture_desktop.py) side by side.
- **Course videos** — [Reuse one browser recording](docs/GUIDE.md#reuse-an-existing-capture) to make a silent clip and a narrated lesson.

### Troubleshoot issues

- **Command-line guides** — [Record a terminal session](docs/GETTING_STARTED.md#terminal-recording) showing a failed command, the fix, and the resulting output.
- **Bug reports** — Record the steps that trigger a bug using an [existing Playwright page](docs/GUIDE.md#bring-a-playwright-page).

## Installation

Use **Python 3.11–3.13** in a [virtual environment](docs/GETTING_STARTED.md#create-a-virtual-environment) with [FFmpeg](docs/GETTING_STARTED.md#install-ffmpeg) installed.

```sh
pip install showflow
```

For browser recordings, install Chromium with `python -m playwright install chromium`. Run `showflow doctor` to check your setup.

To get the example scripts and demo files, clone the repository with Git.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Quickstart

**Browser recordings run locally on macOS, Windows, and Linux.** From the repository root, run [`python examples/quickstart.py`](examples/quickstart.py) to create `visits.mp4`.

**Recording multiple windows** requires Linux with X11. If you use Claude Code or Codex from a Mac or Windows PC, we recommend running the desktop demo on a Linux cloud instance. A background job on that instance can keep recording and rendering even after you turn off your computer, as long as the instance stays running.

To reproduce the VS Code and Chrome demo, [prepare a Linux X11 desktop](docs/GETTING_STARTED.md#desktop-capture) and run [`python examples/live/capture_desktop.py`](examples/live/capture_desktop.py) from the repository root. The [chart_demo helper](examples/live/chart_demo.py) handles mouse and keyboard actions.

```python
from showflow import record_desktop
from chart_demo import chart_demo

with chart_demo() as demo:
    with record_desktop("take.mp4", display=demo.display, fps=60, scale=0.5):
        demo.replace_color("3A8EEE")
        demo.save()
        demo.hover("Thursday")
        demo.hover("Friday")
```

Showflow writes [the 60 fps recording](docs/media/streamlit.mp4) to `take.mp4`.

## Explore

- [Setup and troubleshooting](docs/GETTING_STARTED.md)
- [Playwright integration](docs/GUIDE.md#bring-a-playwright-page)
- [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial)
- [Terminal recording](docs/GETTING_STARTED.md#terminal-recording) (Linux, from source until 0.1.10 ships)
- [Full guide](docs/GUIDE.md)
- [Development](docs/GETTING_STARTED.md#development)
