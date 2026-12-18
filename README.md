# Showflow

**Turn Playwright actions into video tutorials with Python.** Record once, then adjust timing, captions and narration without running the browser again.

## Showflow in action

[![Showflow clicks This week and Compare to reveal 337 more visits on a weekly dashboard.](docs/media/visits.gif)](docs/media/visits.mp4)

This [Python script](examples/quickstart.py) records the [sample dashboard](examples/visits.html) and exports the [1080p video](docs/media/visits.mp4).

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

Run the example above from the repository root.

```sh
python examples/quickstart.py
```

Open **visits.mp4**. Keep the **.project** folder to [export another version](docs/GUIDE.md#reuse-an-existing-capture) or [add a voiceover](docs/GETTING_STARTED.md#add-local-narration). Captions and narration are off by default.

## From a code edit to a live chart

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from orange to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

The [desktop recording](docs/media/streamlit.mp4) uses FFmpeg to capture both windows. In [app.py](examples/live/app.py), changing `#F47C48` to `#3A8EEE` and saving triggers the rerun shown above.

```python
import time
import pandas as pd
import streamlit as st

time.sleep(2)  # Demo delay
visits = pd.read_csv("visits.csv")

st.title("Daily visits")
st.bar_chart(
    visits, x="Day", y="Visits",
    sort=False, color="#3A8EEE"
)
```

[Run the app](docs/GETTING_STARTED.md#run-the-streamlit-app-from-the-preview) · [Sample CSV](examples/live/visits.csv) · [Rebuild the GIFs](docs/GETTING_STARTED.md#how-the-readme-animations-were-made)

## Explore

[Setup and troubleshooting](docs/GETTING_STARTED.md) · [Playwright integration](docs/GUIDE.md#bring-a-playwright-page) · [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial) · [Full guide](docs/GUIDE.md) · [Development](docs/GETTING_STARTED.md#development)
