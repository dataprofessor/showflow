# Showflow

**Turn Python scripts into screen recordings.** Showflow uses Playwright to drive a browser and FFmpeg to render an MP4. Use it for product demos, tutorials and release notes. You can change captions, timing and narration later without repeating the browser actions.

## VS Code and Streamlit on one desktop

Watch a change to `app.py` reach the browser. Saving the new `color` value triggers a Streamlit rerun. Watch the animated status icon and Stop button in the upper right before the chart turns blue. The demo includes `time.sleep(2)` to make the status visible. You can remove that line for faster updates. Hovering over Thursday and Friday reveals the daily counts.

[![Native VS Code and Chrome for Testing side by side in dark mode. Saving app.py updates a live Streamlit bar chart.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

[Watch the 60 fps recording](docs/media/streamlit.mp4) · [Open app.py](examples/live/app.py) · [View the sample CSV](examples/live/visits.csv)

FFmpeg recorded both windows together in one continuous Linux desktop capture. The pointer and keystrokes were automated. This preview uses direct desktop capture independently of Showflow’s browser renderer. See the [desktop lesson guide](GUIDE.md#planning-and-recording-a-coding-tutorial) for Showflow’s own recording workflow.

## Quickstart

Use Python 3.11–3.13. Install [FFmpeg](https://ffmpeg.org/download.html) with FFprobe, libx264 and drawtext, and make sure both commands are on your PATH. On Debian or Ubuntu, install `ffmpeg` and `fonts-dejavu-core`.

From the folder containing `pyproject.toml`, run these commands in a virtual environment.

```sh
python -m pip install .
python -m playwright install chromium
python examples/quickstart.py
```

Open **`visits.mp4`** in your working directory. The new `.project` folder contains the editable capture. The example uses synthetic data and runs locally after installation. No API key or AI agent is required.

The [browser quickstart](examples/quickstart.py) uses a [standalone HTML page](examples/visits.html) so you can try recording without installing Streamlit.

## Run the Streamlit app from the preview

From the repository root, run these commands in a Python 3.11 or 3.12 virtual environment. Start Streamlit in the example folder so pandas can find `visits.csv`.

```sh
cd examples/live
python -m pip install streamlit==1.51.0 pandas==2.3.3
python -m streamlit run app.py --server.runOnSave=true --theme.base=dark
```

The linked app contains the final blue chart. To repeat the edit, start with `color="#F47C48"`, then change it to `color="#3A8EEE"` and save. Hover over Thursday’s bar to check the value. The [bar chart](https://docs.streamlit.io/1.51.0/develop/api-reference/charts/st.bar_chart) keeps the weekdays in CSV order with `sort=False`.

## Make it yours

Replace the sample dashboard with your own URL. Use the visible button text or a Playwright locator. This example saves a named project so you can export it again.

```python
from showflow import Recorder

with Recorder(project="docs", captions=True) as rec:
    rec.open("https://docs.streamlit.io", caption="Explore Streamlit")
    rec.click("API reference", caption="Find a Python function")

rec.export("docs.mp4")
```

Use a fresh name for each capture. To make a smaller review copy from the same recording, load the saved project.

```python
from showflow import Project

project = Project.load("docs")
project.export("review.mp4", quality="draft", captions=False)
```

## Recording options

| Goal | How to do it |
| --- | --- |
| Record at 4K and 60 fps | Use the default `Recorder()` settings. The quickstart uses 1080p at 30 fps for speed. |
| Keep your existing automation | Pass a synchronous Playwright page to `Recorder(page=page)` and wrap actions in `rec.scene()`. |
| Explain a line of code | Use `rec.highlight("st.bar_chart")` to select visible text. |
| Add captions | Set `captions=True` and pass `caption=` to actions. The container defaults to 50% opacity. |
| Add voice later | Save `narration=` text on each action. Run `showflow download` once before exporting with `narration=True`. |

Captions and speech are off by default. Keep project folders private if they contain personal data, internal pages or sensitive text. Hosted narration sends the script to the provider you choose.

## Guides

[Full guide](GUIDE.md) · [Existing Playwright pages](GUIDE.md#bring-a-playwright-page) · [Narration and credentials](GUIDE.md#narration-and-credentials) · [Agent workflows](GUIDE.md#intent-and-agent-tools) · [Desktop tutorials](GUIDE.md#planning-and-recording-a-coding-tutorial)
