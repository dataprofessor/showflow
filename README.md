# Showflow

**Turn Playwright actions into video tutorials with Python.** Record once, then adjust timing, captions and narration without running the browser again.

## Showflow in action

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from orange to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

Python selects the chart color in VS Code, types `3A8EEE` and saves [app.py](examples/live/app.py). Streamlit redraws the chart in Chrome. The [desktop script](examples/live/capture_desktop.py) uses FFmpeg directly to record both windows.

Run [make_gif.py](examples/live/make_gif.py) from the repository root to turn the [original recording](docs/media/streamlit.mp4) into this GIF.

```python
import subprocess

filters = (
    "fps=20,scale=1530:732:flags=lanczos,split[a][b];"
    "[a]palettegen=stats_mode=full[p];"
    "[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle"
)
subprocess.run([
    "ffmpeg", "-n", "-i", "docs/media/streamlit.mp4",
    "-filter_complex", filters, "-loop", "0", "streamlit.gif",
], check=True)
```

[How the recording works](docs/GETTING_STARTED.md#how-the-readme-gif-was-made) · [Run the Streamlit app](docs/GETTING_STARTED.md#run-the-streamlit-app-from-the-preview)

## Installation

Start with **Python 3.11–3.13** in a virtual environment and [install FFmpeg](docs/GETTING_STARTED.md#install-ffmpeg).

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
python -m pip install .
python -m playwright install chromium
showflow doctor
```

## Quickstart

Run `python examples/quickstart.py` to record the [local dashboard](examples/visits.html) with Showflow.

```python
from pathlib import Path
from showflow import Recorder

page = Path(__file__).with_name("visits.html")
with Recorder(resolution="1080p", fps=30) as rec:
    rec.page.set_content(page.read_text(encoding="utf-8"))
    rec.show("Weekly visits")
    rec.click("This week")
    rec.click("Compare")
rec.export("visits.mp4")
```

Open **visits.mp4**. Keep the **.project** folder to [export another version](docs/GUIDE.md#reuse-an-existing-capture) or [add a voiceover](docs/GETTING_STARTED.md#add-local-narration). Captions and narration are off by default.

## Explore

[Setup and troubleshooting](docs/GETTING_STARTED.md) · [Playwright integration](docs/GUIDE.md#bring-a-playwright-page) · [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial) · [Full guide](docs/GUIDE.md) · [Development](docs/GETTING_STARTED.md#development)
