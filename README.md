# Showflow

**Turn Python scripts into screen recordings.** Showflow uses Playwright to drive a browser and FFmpeg to render an MP4. Use it for product demos, tutorials and release notes. You can change captions, timing and narration later without repeating the browser actions.

## Linux desktop preview with VS Code and Streamlit

Watch a change to `app.py` reach the browser. Saving the new `color` value triggers a Streamlit rerun. Watch the animated status icon and Stop button in the upper right before the chart turns blue. The demo includes `time.sleep(2)` to make the status visible. You can remove that line for faster updates. Hovering over Thursday and Friday reveals the daily counts.

[![Native VS Code and Chrome for Testing side by side in dark mode. Saving app.py updates a live Streamlit bar chart.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

[Watch the 60 fps recording](docs/media/streamlit.mp4) · [Open app.py](examples/live/app.py) · [View the sample CSV](examples/live/visits.csv)

FFmpeg recorded both windows together in one continuous Linux desktop capture. The pointer and keystrokes were automated. This preview uses direct desktop capture independently of Showflow’s browser renderer. See the [desktop lesson guide](docs/GUIDE.md#planning-and-recording-a-coding-tutorial) for Showflow’s own recording workflow.

## Installation

Use **Python 3.11–3.13** in a fresh virtual environment. These steps cover browser recordings. Desktop tutorials have [additional Linux requirements](https://github.com/dataprofessor/showflow/blob/master/docs/GUIDE.md#planning-and-recording-a-coding-tutorial).

### Install FFmpeg

Choose the command for your system. Showflow uses FFmpeg with `libx264` and `drawtext`, plus FFprobe.

| System | Command |
| --- | --- |
| macOS with Homebrew | `brew install ffmpeg-full` |
| Windows with WinGet | `winget install --id Gyan.FFmpeg -e` |
| Debian or Ubuntu | `sudo apt update && sudo apt install ffmpeg fonts-dejavu-core` |

On macOS, run `export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"` in your shell. On Windows, reopen the terminal after installation. For other systems, see the [FFmpeg downloads](https://ffmpeg.org/download.html).

### Create a virtual environment

Start in an empty working folder. Use an interpreter in the supported range.

| System | Create | Activate |
| --- | --- | --- |
| macOS or Linux | `python3.12 -m venv .venv` | `source .venv/bin/activate` |
| Windows PowerShell | `py -3.12 -m venv .venv` | `.\.venv\Scripts\Activate.ps1` |

### Install Showflow

To install the current GitHub version, run these commands in a terminal with Git installed.

```sh
git clone https://github.com/dataprofessor/showflow.git
python -m pip install ./showflow
```

If you already have the repository, run `python -m pip install .` from its root. Once Showflow is published on PyPI, you can use `python -m pip install showflow` instead of cloning.

The wheel includes fonts for captions and inline code. Kokoro ONNX and its Python dependencies are installed even for silent recordings. The voice data is a separate download.

### Set up Chromium and verify the installation

```sh
python -m playwright install chromium
showflow --version
showflow doctor
```

The doctor command checks Python, FFmpeg, FFprobe, Pillow and Kokoro ONNX, launches headless Chromium and captures a blank page. It verifies any local narration files without downloading them. A failed dependency check returns exit code 1. An optional voice file notice is safe to ignore for silent recordings.

Showflow probes a blank screenshot before recording. In automatic mode it tries Chromium on PATH if present, then Playwright’s headless shell and full Chromium. The first working browser wins. Doctor reports the version and fallback details. To force full Chromium on a Mac, run `export SHOWFLOW_CHROMIUM=full` and repeat `showflow doctor` in the same terminal. In PowerShell use `$env:SHOWFLOW_CHROMIUM="full"`. Other choices are `auto`, `shell` and `system`. An existing Playwright page stays in its original browser.

## Quickstart

Save the following as `first_demo.py` and run `python first_demo.py` in a writable directory. The page runs locally without an account, API key or external website.

```python
from showflow import Recorder

with Recorder(resolution="1080p", fps=30) as rec:
    rec.page.set_content("""
        <h1>Weekly visits</h1>
        <button onclick="this.textContent='Up 12%'">Compare</button>
    """)
    rec.show("Weekly visits", narration="Here are this week's visits.")
    rec.click("Compare", narration="Visits increased by twelve percent.")
rec.export("visits.mp4")
```

Open **visits.mp4** to see the result. Showflow also saves an editable `.project` folder. Keep this folder if you want to change the timing, captions or speech later.

### Add local narration

Narration is off by default. The standard installation includes Kokoro ONNX. Download the model and voices once (about 115 MiB), then list the available voices.

```sh
showflow download
showflow voices
```

Append these lines to the script and run it again. The two exports share one capture. Choose any voice ID from the list or use `narration=True` for the default voice, `af_heart`.

```python
from showflow import Narration

rec.export("spoken.mp4", narration=Narration(voice="am_michael"))
```

For narrated demos, pass `pacing="adaptive"` to shorten automatic pauses where the picture is still. The default `"original"` preserves reading time. Both allow extra time for the voice to finish.

### Troubleshooting

| Symptom | What to do |
| --- | --- |
| No compatible distribution | Check `python --version` and use Python 3.11–3.13. |
| Shell cannot find `showflow` | Activate the environment where you installed it and check `python -m pip show showflow`. |
| FFmpeg or FFprobe fails | Run `ffmpeg -version` and `ffprobe -version`. Check PATH and install a build with the encoder and filter listed above. |
| Chromium fails to launch | Run `python -m playwright install chromium`. On supported Linux systems use `python -m playwright install --with-deps chromium` to install system libraries too. |
| Project already exists | Choose a fresh name after an interrupted capture. Keep existing `.project` folders for later exports. |
| Locator matches multiple elements | Pass a unique locator such as `rec.page.get_by_role("link", name="API reference", exact=True)`. |
| Voice files missing or damaged | Run `showflow download` and repeat `showflow doctor`. |

For a second example, run `python examples/quickstart.py` from the repository root in a fresh checkout. It uses a [standalone HTML page](examples/visits.html) and also writes `visits.mp4`.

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
    link = rec.page.get_by_role("link", name="API reference", exact=True)
    rec.click(link, caption="Find a Python function")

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

[Full guide](docs/GUIDE.md) · [Existing Playwright pages](docs/GUIDE.md#bring-a-playwright-page) · [Narration and credentials](docs/GUIDE.md#narration-and-credentials) · [Agent workflows](docs/GUIDE.md#intent-and-agent-tools) · [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial)

## Development

The library and its bundled assets live in [src/showflow](src/showflow). See [examples](examples) for runnable demos and [tests](tests) for regression coverage.

From the repository root, after installing FFmpeg and activating your virtual environment, run

```sh
python -m pip install -r requirements.txt -e .
python -m playwright install chromium
python -m unittest discover -s tests
```

Run the local cursor demo with `showflow demo`. See the [release guide](docs/RELEASING.md) for packaging and publication.
