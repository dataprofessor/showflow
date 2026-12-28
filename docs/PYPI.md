# Showflow

Record a browser walkthrough in Python. Save the capture as an editable project and export MP4s with cursor motion, captions and optional narration. You can re-export without repeating browser actions.

You can also [record a standalone terminal](https://github.com/dataprofessor/showflow/blob/master/docs/GETTING_STARTED.md#terminal-recording) using Apple Terminal with zsh on macOS 15+, or Bash or zsh on Linux. Linux also supports the VS Code integrated terminal.

## New in 0.1.20

[Record a guarded browser session](https://dataprofessor.github.io/showflow/agents/browser/). Reuse Chromium across isolated jobs, request incremental snapshots and replay verified rehearsals. Connect an external planner through a restricted set of actions.

Private profiles are optional. Sign in off camera with an unlocked OS keychain. Use reviewed, read-only pages and accounts without billing. The guarded driver blocks financial actions, but websites can attach side effects to page loads. Image-only button recognition requires a separate Tesseract installation with English data.

[Explore native capture](https://dataprofessor.github.io/showflow/NATIVE_CAPTURE/) for selected macOS windows, pointer cleanup and editable HyperFrames exports.

## Previously in 0.1.17

[See the new caption defaults](https://dataprofessor.github.io/showflow/visual/captions/). Captions start at the bottom left with 42% background transparency. The bundled recording skill uses the same settings.

Choose from 100 Spectrum backgrounds, check local capture support with `showflow capabilities` and review exports with `showflow review`. Managed VS Code and browser layouts are available in preview on macOS and Windows.

## Previously in 0.1.16

[Time a lesson to its narration](https://dataprofessor.github.io/showflow/features/narration/#give-viewers-time-to-follow-along) with instructor pacing, verified phrase selections and live pauses. Repeat exports can reuse window transitions and optionally cache local Kokoro speech.

## Previously in 0.1.15

Desktop lessons can switch between colorful and monochrome Mission Control Docks or use your own local icon sheet. Showflow includes 35 recorded keyboard sounds and uses a standalone terminal for verified launches without a code walkthrough.

## Previously in 0.1.14

Use `showflow skills` for version-matched project links or `showflow skills --global` for cross-project discovery. [Install a project skill](https://dataprofessor.github.io/showflow/agents/skills/) and check for missing steps between repository discovery and a working local application.

## Previously in 0.1.13

Use [instructional lower thirds](https://dataprofessor.github.io/showflow/features/captions/) with a heading, description and progress indicator. Preview six themes on a real video frame, export SRT and WebVTT tracks and reuse a TOML configuration across lessons. Existing compact captions remain the default.

## Previously in 0.1.12

[Rehearse a read-only browser tour](https://dataprofessor.github.io/showflow/features/verification/#rehearse-and-check-a-walkthrough) before recording. Use [automatic page zoom](https://dataprofessor.github.io/showflow/features/camera/#automatic-page-zoom) and adaptive pauses for code and charts. After export, review `rec.report()` for interaction checks, privacy observations and visual warnings. [Retake one scene](https://dataprofessor.github.io/showflow/features/verification/#record-a-replacement-scene) while keeping the rest of the recording.

Upgrading? Run `python -m pip install --upgrade showflow`, then refresh Chromium with `python -m playwright install chromium`. Strict verification now rejects clicks when the only evidence is an unchanged path, element or visible message.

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

```sh
python -m pip install showflow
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

with Recorder(
    "tutorial",
    browser=Browser(name="none"),
    resolution="1080p",
    fps=30,
) as rec:
    rec.open("https://docs.python.org/3/", caption="Find the Python tutorial.")
    rec.click(
        "Tutorial",
        narration="Open the tutorial in "
                  "the Python documentation.",
    )
    rec.page.wait_for_url(
        "**/tutorial/index.html"
    )
    rec.show(
        "css=h1",
        narration="Choose a chapter to "
                  "start learning Python.",
    )

rec.export("tutorial.mp4")
```

Open **tutorial.mp4** to see the result. Showflow also saves the editable project in `tutorial.project`. Keep this folder if you want to change the timing, captions or speech later.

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

Showflow code is MIT licensed. See the included THIRD_PARTY.md for font and runtime licensing details.
