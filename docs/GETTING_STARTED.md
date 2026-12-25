# Getting started with Showflow

## Installation

Use **Python 3.11–3.13** in a fresh virtual environment. These steps cover browser recordings. Desktop tutorials have [additional Linux requirements](features/desktop.md#planning-and-recording-a-coding-tutorial).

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

```sh
pip install showflow
```

**Install with an AI agent** — Copy this prompt into Codex, Claude Code or another coding agent on the computer where you’ll record.

```text
Set up Showflow for browser recording on this computer. Detect my OS
and use Python 3.11–3.13 in a project virtual environment. Create one
if needed. Install any missing prerequisites, including FFprobe and
FFmpeg with libx264 and drawtext. On Linux, check Chromium dependencies.

In the activated environment, run:
python -m pip install showflow
python -m playwright install chromium
python -m pip check
showflow doctor

Fix any failures and rerun the checks. Skip optional voice downloads.
Tell me what passed, what’s still blocked and how to reactivate the environment.
```

**Showflow 0.1.14** includes an optional [recording skill](agents/skills.md). Run `showflow skills --list` to inspect bundled instructions offline. Run `showflow skills` in the project for version-matched links or `showflow skills --global` for cross-project discovery. Add `--yes` for an authorized non-interactive installation.

**Showflow 0.1.13** adds [instructional lower thirds](features/captions.md), single-frame previews, reusable themes and SRT and WebVTT export.

**Showflow 0.1.12** adds [automatic page zoom](features/camera.md#automatic-page-zoom), [read-only rehearsal and recording reports](features/verification.md#rehearse-and-check-a-walkthrough), and [single-scene retakes](features/verification.md#record-a-replacement-scene). To upgrade an existing installation, run `python -m pip install --upgrade showflow`, then `python -m playwright install chromium` and `showflow doctor`.

The package includes [privacy and redaction](features/privacy.md), [visual review](features/review.md) and [scene replacement](projects.md#replace-one-recorded-scene). It also includes [recording presets and verification](features/verification.md), editor and terminal methods, Playwright capture and Linux X11 display recording.

**Optional source install.** To work with the latest checkout, use the following commands in your virtual environment instead of installing from PyPI. If you already have a checkout, run just the final command from its root.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
python -m pip install .
```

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

Save the following as `first_demo.py` and run `python first_demo.py` in a writable directory with internet access. It opens the Python documentation and clicks the Tutorial link.

```python
from showflow import Browser, Recorder

# Capture the live page without adding a decorative browser frame.
with Recorder("tutorial", browser=Browser(name="none"), resolution="1080p", fps=30) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", narration="Open the tutorial in the Python documentation.")
    rec.page.wait_for_url("**/tutorial/index.html")
    rec.show("css=h1", narration="Choose a chapter to start learning Python.")

rec.export("tutorial.mp4")
```

Open **tutorial.mp4** to see the result. Showflow also saves the editable project in `tutorial.project`. [Keep this folder](projects.md) if you want to change the timing, captions or speech later.

### Add local narration

Narration is off by default. The standard installation includes Kokoro ONNX. Download the model and voices once (about 115 MiB), then list the available voices.

```sh
showflow download
showflow voices
```

Run this Python snippet in the same directory to narrate the saved capture without visiting the site again. The default voice is `af_heart`. To choose another, import `Narration` from `showflow` and replace `True` with `Narration(voice="am_michael")`.

```python
from showflow import Project

Project.load("tutorial").export("spoken.mp4", narration=True, pacing="adaptive")
```

For narrated demos, pass `pacing="adaptive"` to shorten automatic pauses where the picture is still. The default `"original"` preserves reading time. Both allow extra time for the voice to finish.

### Troubleshooting

| Symptom | What to do |
| --- | --- |
| No compatible distribution | Check `python --version` and use Python 3.11–3.13. |
| Shell cannot find `showflow` | Activate the environment where you installed it and check `python -m pip show showflow`. |
| FFmpeg or FFprobe fails | Run `ffmpeg -version` and `ffprobe -version`. Check PATH and install a build with the encoder and filter listed above. |
| Chromium fails to launch | Run `python -m playwright install chromium`. On supported Linux systems use `python -m playwright install --with-deps chromium` to install system libraries too. |
| Chromium reports `ERR_CERT_AUTHORITY_INVALID` | Check the site in Chromium. On a managed network, ask your administrator to configure the trusted proxy certificate for the recording account. The blank page check in `showflow doctor` does not test site certificates. |
| Project already exists | Choose a fresh name after an interrupted capture. Keep existing `.project` folders for later exports. |
| Locator matches multiple elements | Pass a unique locator such as `rec.page.get_by_role("link", name="API reference", exact=True)`. |
| Voice files missing or damaged | Run `showflow download` and repeat `showflow doctor`. |

The same [Quickstart script](https://github.com/dataprofessor/showflow/blob/master/examples/quickstart.py) is available in the repository. For full window capture, see the [live browser examples](https://github.com/dataprofessor/showflow/blob/master/README.md#use-cases).

## Run the Streamlit app from the preview

From the repository root, run these commands in a Python 3.11 or 3.12 virtual environment. Start Streamlit in the example folder so pandas can find `visits.csv`.

```sh
cd examples/live
python -m pip install streamlit==1.51.0 pandas==2.3.3 altair==5.5.0
python -m streamlit run app.py --server.runOnSave=true --theme.base=dark
```

The linked app contains the final blue chart. To repeat the edit, start with `color="#22C55E"`, then change it to `color="#3A8EEE"` and save. Hover over Thursday’s bar to check the value. The [Altair chart](https://docs.streamlit.io/1.51.0/develop/api-reference/charts/st.altair_chart) keeps weekdays in CSV order with `sort=None`. The bar width is relative to the space for each weekday. Reduce `width={"band": 1.03}` to `width={"band": 0.85}` for wider gaps.

## How the README GIF was made

From the repository root, run `python examples/live/make_gif.py` with FFmpeg on your PATH. It reads the bundled [60 fps MP4](media/streamlit.mp4) and writes a looping 20 fps `streamlit.gif` in the current directory. The script refuses to overwrite an existing output. No desktop setup is needed for this step.

### Terminal recording

Use Showflow 0.1.10 or later and complete the Chromium setup above.

#### macOS

On macOS 15 or later, install Xcode Command Line Tools (`xcode-select --install`) and allow Screen Recording for the app launching the script. See [the native Terminal example](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/mac.py). From the repository root, run

```sh
cd examples/terminal
python mac.py
```

Showflow opens a separate Apple Terminal window, starts an interactive zsh session and captures that window with ScreenCaptureKit. Keep it visible and avoid switching tabs or typing into it. The window uses your Terminal profile. Choose the font, colors and size there before recording. The Linux background and transparency options do not style Apple Terminal. To frame the exported video on a local wallpaper, follow [the macOS example](https://github.com/dataprofessor/showflow/blob/master/README.md#troubleshoot-issues). The framing step uses FFmpeg and Pillow independently of the recorder.

The README GIF shows Apple Terminal on a disposable macOS 26 runner. The [recording setup](https://github.com/dataprofessor/showflow/blob/014270f4be494c81dddec8d795bb3e395206f22c/.github/workflows/mac-terminal.yml) uses a 104 × 24 dark profile with 15 pt Menlo. The demo activates a Python virtual environment named `showflow`, shortens the runner hostname, and pauses between command arguments. To preserve the red, yellow and green window buttons, the runner records the Terminal area of its disposable display and excludes other windows. The standard recorder captures only the selected window and keeps your username and hostname out of its prompt. In that mode, macOS may display a sharing badge.

Commands run in the script's current working directory with your account permissions and a temporary shell home. Use only trusted commands, keep secrets out of the recording and use a disposable copy of your project if commands change files. If the window cannot be identified, capture stops without falling back to the full screen.

#### Linux

On Debian or Ubuntu, install the native dependencies with

```sh
sudo apt install xvfb xauth zsh bash util-linux fonts-dejavu-core python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-vte-2.91 libxtst6
```

```python
from showflow import Recorder

with Recorder(environment="macos", background="tide",
              terminal_background="#1E1E1E", terminal_transparency=0.30) as rec:
    rec.open_terminal()
    rec.run('echo "Hello from Showflow"')
rec.export("terminal.mp4")
```

The recorder runs a real shell in GTK/VTE on a private X11 display. `environment="macos"` styles the window and defaults to zsh. `environment="ubuntu"` defaults to Bash. Both run on Linux. Use `rec.open_terminal(shell="bash")` to override the shell. Replace `background="tide"` with `background_image="wallpaper.jpg"` to use your own image. Transparency ranges from 0 (opaque by default) to 1 (clear) and affects only the standalone terminal body. Output is 2048 × 1080.

Run only trusted, single-line commands. The working directory is temporary, but commands run with your account permissions. Keep secrets out of recordings. By default a failed command raises `CalledProcessError`. Use `check=False` to inspect its return code or `timeout=10` to limit a command to ten seconds.

For the [integrated terminal example](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/demo.py), install VS Code and the desktop dependencies below. Calling `open_editor()` before `open_terminal()` selects VS Code’s Bash terminal.

### Desktop capture

[The desktop demo script](https://github.com/dataprofessor/showflow/blob/master/examples/live/capture_desktop.py) calls Showflow’s `record_desktop` to capture a local X11 display and its pointer. [chart_demo.py](https://github.com/dataprofessor/showflow/blob/master/examples/live/chart_demo.py) drives the mouse and keyboard. The helper uses fixed coordinates and assumes both apps are already open. Install NumPy with `python -m pip install numpy` for the `background="blue-green"` option. This example sets the gradient, rounded corners and shadows on the disposable display before capture. Omit the option to keep the display unchanged.

`record_desktop(output, *, display, fps=60, scale=1.0)` writes a silent MP4 when the context closes. Choose 30 or 60 fps and a scale above zero up to 1. The demo halves each dimension to produce 2040 × 976 video. Desktop mode records every visible window and does not create an editable browser project.

Only use a **disposable private display**. This script sends real clicks, types text and saves the focused file. The [example app](https://github.com/dataprofessor/showflow/blob/master/examples/live/app.py) ships with the final blue chart. From the repository root, prepare a green copy without modifying your checkout.

```sh
repo="$(pwd)"
work="$(mktemp -d)"
mkdir "$work/daily-visits"
cp examples/live/visits.csv "$work/daily-visits/"
sed 's/#3A8EEE/#22C55E/' examples/live/app.py > "$work/daily-visits/app.py"
cd "$work"
pwd
```

Keep this shell open. In a second shell, start Streamlit from the temporary `daily-visits` directory using the [app setup](#run-the-streamlit-app-from-the-preview). Use the copied app throughout the recording.

- Use an isolated 4080 × 1952 Xvfb screen with XTEST, libX11, libXtst, xwininfo and FFmpeg with x11grab. Set `DEMO_DISPLAY` to its display name and supply its Xauthority file. Leave your normal `DISPLAY` unchanged.
- Place VS Code at (96, 96) and Chrome at (2064, 96), both 1920 × 1760. Open the copy of `app.py` in VS Code and the running app in Chrome. The original scale factors were 3 and 2.7 respectively.
- Check that the six hex digits for green span (974, 1196) to (1188, 1200) in physical pixels. Close banners and notifications. The demo uses a 20 px editor font, 32 px line height, 28 px top padding, no breadcrumbs and no minimap. Adjust the helper for any layout differences. The movement helper uses half-resolution coordinates.
- In the first shell, run `python "$repo/examples/live/capture_desktop.py"` from `$work`, the parent of `daily-visits`. It writes `take.mp4`. To encode your own take, substitute that path for the bundled MP4 in the GIF script.

For a guided workflow with separate editor and browser scenes, see [recording a coding tutorial](features/desktop.md#planning-and-recording-a-coding-tutorial).

## Make it yours

Start with the live Streamlit documentation or substitute your own URL and link text. Use the visible button text or a Playwright locator. This example saves a named project so you can export it again.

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

[Full guide](GUIDE.md) · [Existing Playwright pages](features/browser.md#bring-a-playwright-page) · [Narration and credentials](features/narration.md#narration-and-credentials) · [Agent workflows](agents/tools.md#intent-and-agent-tools) · [Desktop tutorials](features/desktop.md#planning-and-recording-a-coding-tutorial)

## Development

See [Contributing](https://github.com/dataprofessor/showflow/blob/master/CONTRIBUTING.md) for the development workflow and [testing](development/testing.md) for clean installation checks.

The library and its bundled assets live in [src/showflow](https://github.com/dataprofessor/showflow/tree/master/src/showflow). See [examples](https://github.com/dataprofessor/showflow/tree/master/examples) for runnable demos and [tests](https://github.com/dataprofessor/showflow/tree/master/tests) for regression coverage.

From the repository root, after installing FFmpeg and activating your virtual environment, run

```sh
python -m pip install -r requirements.txt -e .
python -m playwright install chromium
python -m unittest discover -s tests
```

Run the local cursor demo with `showflow demo`. See the [release guide](RELEASING.md) for packaging and publication.
