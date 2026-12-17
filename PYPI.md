# Showflow

Record a browser walkthrough in Python. Save the capture as an editable project and export MP4s with cursor motion, captions and optional narration. You can re-export without repeating browser actions.

## Install

Use Python 3.11–3.13. Install [FFmpeg](https://ffmpeg.org/download.html) with FFprobe, libx264 and drawtext on your PATH. On Ubuntu install `ffmpeg` and `fonts-dejavu-core`.

```sh
python -m pip install showflow
python -m playwright install chromium
```

## Record a local page

Run this script in a fresh directory.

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

## Add local narration

Narration is off by default. Kokoro ONNX is installed with Showflow. Run `showflow download` once to fetch about 115 MiB of checksummed model and voice files, then run `showflow voices` to list voices. No API key is needed.

After downloading, add this line after the first export to create a second video from the same capture.

```python
rec.export("spoken.mp4", narration=True)
```

Showflow code is MIT licensed. See the included THIRD_PARTY.md for font and runtime licensing details.
