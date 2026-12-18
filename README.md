# Showflow

**Record browser and desktop demos with Python.** Turn Playwright actions into editable tutorials or capture multiple windows together on Linux.

## Showflow in action

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from orange to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

Showflow records VS Code and Chrome together. Saving a new color in [app.py](examples/live/app.py) triggers a Streamlit rerun, then the pointer reveals Thursday’s and Friday’s totals.

## Quickstart

This is the [script](examples/live/capture_desktop.py) that recorded the demo. It requires a [prepared Linux X11 desktop](docs/GETTING_STARTED.md#desktop-capture) and the [chart_demo helper](examples/live/chart_demo.py) for the mouse and keyboard actions.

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

Showflow writes [the 60 fps recording](docs/media/streamlit.mp4) to `take.mp4`. For a browser-only example on macOS, Windows or Linux, run [`python examples/quickstart.py`](examples/quickstart.py) after installation.

## Installation

Start with **Python 3.11–3.13** in a virtual environment and [install FFmpeg](docs/GETTING_STARTED.md#install-ffmpeg).

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
python -m pip install .
python -m playwright install chromium
showflow doctor
```

## Explore

[Setup and troubleshooting](docs/GETTING_STARTED.md) · [Playwright integration](docs/GUIDE.md#bring-a-playwright-page) · [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial) · [Full guide](docs/GUIDE.md) · [Development](docs/GETTING_STARTED.md#development)
