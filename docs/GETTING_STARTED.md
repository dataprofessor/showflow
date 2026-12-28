# Getting started with Showflow

**First recording?** Follow the installation steps, then run the [Quickstart](#quickstart) to create `tutorial.mp4`. If you prefer a coding agent, [give it the installation prompt](agents/index.md#installation-prompt) and continue once `showflow doctor` passes.

For agent-controlled sessions, see [browser profiles and safety](agents/browser.md).

## Installation

Use **Python 3.11–3.13** in a fresh virtual environment. These steps cover browser recordings. For VS Code, Apple Terminal or an existing Playwright script, [check the platform table](methods.md) first.

### Install FFmpeg

Choose the command for your system. Showflow uses FFmpeg with `libx264` and `drawtext`, plus FFprobe.

| System | Command |
| --- | --- |
| macOS with Homebrew | `brew install ffmpeg-full` |
| Windows with WinGet | `winget install --id Gyan.FFmpeg -e` |
| Debian or Ubuntu | `sudo apt update && sudo apt install ffmpeg fonts-dejavu-core` |

On macOS, run `export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"` in your shell. On Windows, reopen the terminal after installation. For other systems, see the [FFmpeg downloads](https://ffmpeg.org/download.html).

### Create a virtual environment

Start in an empty working folder. The commands use Python 3.12. Substitute your installed 3.11 or 3.13 interpreter if needed.

| System | Create | Activate |
| --- | --- | --- |
| macOS or Linux | `python3.12 -m venv .venv` | `source .venv/bin/activate` |
| Windows PowerShell | `py -3.12 -m venv .venv` | `.\.venv\Scripts\Activate.ps1` |

### Install Showflow

For a manual setup, run the three commands below and then [record your first video](#quickstart).

```sh
python -m pip install showflow
python -m playwright install chromium
showflow --version
showflow doctor
```

The multi-window examples require **0.1.16 or later**. If you see an older version, run `python -m pip install --upgrade showflow` and repeat the checks.

The doctor command checks Python, FFmpeg, FFprobe, Pillow and Kokoro ONNX, launches headless Chromium and captures a blank page. It verifies any local narration files without downloading them. A failed dependency check returns exit code 1. An optional voice file notice is safe to ignore for silent recordings.

??? info "Install with a coding agent"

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

??? info "Install from source or upgrade"

    **Optional source install.** To work with the latest checkout, use the following commands in your virtual environment instead of installing from PyPI. If you already have a checkout, run just the final command from its root.

    ```sh
    git clone https://github.com/dataprofessor/showflow.git
    cd showflow
    python -m pip install .
    ```

    The wheel includes fonts for captions and inline code. Kokoro ONNX and its Python dependencies are installed even for silent recordings. The voice data is a separate download.

    **Existing installation?** Run `showflow --version` and check the [changelog](changelog.md). To upgrade, run `python -m pip install --upgrade showflow`, then repeat the Chromium and doctor commands. For optional agent integration, [inspect the bundled skill](agents/skills.md).

??? info "Choose a different Chromium installation"

    Showflow probes a blank screenshot before recording. In automatic mode it tries Chromium on PATH if present, then Playwright’s headless shell and full Chromium. The first working browser wins. Doctor reports the version and fallback details. To force full Chromium on a Mac, run `export SHOWFLOW_CHROMIUM=full` and repeat `showflow doctor` in the same terminal. In PowerShell use `$env:SHOWFLOW_CHROMIUM="full"`. Other choices are `auto`, `shell` and `system`. An existing Playwright page stays in its original browser.

## Quickstart

**Your first video will be silent.** The `narration=` lines save a script for an optional voiceover. No voice download or API key is needed.

Save the following as `first_demo.py` and run `python first_demo.py` in a writable directory with internet access. It opens the Python documentation and clicks the Tutorial link.

<div class="sf-first" markdown>

<div markdown>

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

</div>

<div markdown>

<video controls muted playsinline preload="none" aria-label="Quickstart recording of the Python tutorial" poster="../media/quickstart.webp" src="media/quickstart.mp4"></video>

**Expected result** · 1080p at 30 fps. Watch the pointer select **Tutorial** and the chapter list appear.

</div>

</div>

Open **tutorial.mp4** in the folder where you ran the command. Showflow also saves the editable project in `tutorial.project`. [Keep this folder](projects.md) if you want to change the timing, captions or speech later.

**Try another take** with a new project name and output filename. To change only the voice or captions, reuse the existing project.

[Add a voiceover](tutorials/voiceover.md) · [Record your own site](features/browser.md) · [Compare recording methods](methods.md)

### Add local narration

[Turn this recording into a narrated tutorial](tutorials/voiceover.md) with the saved script and a local Kokoro voice.

### Troubleshooting

[Look up a failed check or recording error](troubleshooting.md). If you need help, share the failing command and sanitized error output.

## Other recording setups

### Desktop capture

For real browser controls, selected Mac windows and editable media, see [Capture real application windows](NATIVE_CAPTURE.md).

Choose [managed VS Code and browser windows](desktop-setup.md#managed-windows) or [the original fixed-position desktop demo](desktop-setup.md#desktop-capture).

### Terminal recording

<span id="macos"></span>
<span id="linux"></span>

Follow the setup for [Apple Terminal](desktop-setup.md#macos) or [a Linux shell](desktop-setup.md#linux).

### How the README GIF was made

[Recreate the Streamlit recording or convert the bundled video](desktop-setup.md#run-the-streamlit-app-from-the-preview).
