# Showflow

Record a browser walkthrough in Python. Save the capture as an editable project and export MP4s with cursor motion, captions and optional narration. You can re-export without repeating browser actions.

## Installation

Use **Python 3.11–3.13** in a fresh virtual environment. These steps cover browser recordings. Desktop tutorials have [additional Linux requirements](https://github.com/dataprofessor/showflow/blob/master/GUIDE.md#planning-and-recording-a-coding-tutorial).

### Install FFmpeg

Choose the command for your system. Showflow uses FFmpeg with `libx264` and `drawtext`, plus FFprobe.

| System | Command |
| --- | --- |
| macOS with Homebrew | `brew install ffmpeg-full` |
| Windows with WinGet | `winget install --id Gyan.FFmpeg -e` |
| Debian or Ubuntu | `sudo apt update && sudo apt install ffmpeg fonts-dejavu-core` |

On macOS, run `export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"` in your shell. On Windows, reopen the terminal after installation. For other systems, see the [FFmpeg downloads](https://ffmpeg.org/download.html).

### Install Showflow

```sh
python -m pip install showflow
```

### Set up Chromium and verify the installation

```sh
python -m playwright install chromium
showflow --version
showflow doctor
```

The doctor command checks Python, FFmpeg, FFprobe, Pillow and Kokoro ONNX, launches headless Chromium and captures a blank page. It verifies any local narration files without downloading them. A failed dependency check returns exit code 1. An optional voice file notice is safe to ignore for silent recordings.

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

### Troubleshooting

| Symptom | What to do |
| --- | --- |
| No compatible distribution | Check `python --version` and use Python 3.11–3.13. |
| Shell cannot find `showflow` | Activate the environment where you installed it and check `python -m pip show showflow`. |
| FFmpeg or FFprobe fails | Run `ffmpeg -version` and `ffprobe -version`. Check PATH and install a build with the encoder and filter listed above. |
| Chromium fails to launch | Run `python -m playwright install chromium`. On supported Linux systems use `python -m playwright install --with-deps chromium` to install system libraries too. |
| Voice files missing or damaged | Run `showflow download` and repeat `showflow doctor`. |

Showflow code is MIT licensed. See the included THIRD_PARTY.md for font and runtime licensing details.
