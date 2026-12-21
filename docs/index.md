---
title: Home
hide:
  - navigation
  - toc
---

<div class="sf-intro" markdown>

<div class="sf-copy" markdown>

<span class="sf-label">Python screen recording</span>

# Turn Python scripts into polished screencasts.

Record a browser walkthrough once. Export a silent demo, add a voiceover or share a looping GIF without repeating the clicks.

[Record your first video](GETTING_STARTED.md#quickstart){ .md-button .md-button--primary }

[Explore tutorials →](tutorials/index.md){ .sf-link }
[Visual Examples →](visual/index.md){ .sf-link }

</div>

<div class="sf-demo" markdown>

[![VS Code changes the color of a Streamlit chart in Chrome](media/streamlit.gif)](tutorials/streamlit.md)

[Make this GIF →](tutorials/streamlit.md) &nbsp; VS Code + Streamlit

</div>

</div>

## Install Showflow

[PyPI · 0.1.10](https://pypi.org/project/showflow/0.1.10/){ .sf-version } &nbsp; [View on GitHub →](https://github.com/dataprofessor/showflow){ .sf-repo }

Use [Python 3.11–3.13 and FFmpeg with FFprobe](GETTING_STARTED.md#installation) in a virtual environment. Local recording needs no API key.

```sh
pip install showflow
python -m playwright install chromium
showflow doctor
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

## Visual Examples

Play real recordings side by side to see how cursor speed, camera zoom, backgrounds and captions change a walkthrough. Compare narration voices or watch the same click at 30 and 60 fps.

<div class="sf-gallery" markdown>

<div markdown>

[![Streamlit documentation in dark mode](media/visual/dark.webp)](visual/appearance.md)

[Compare themes and backgrounds →](visual/appearance.md)

</div>

<div markdown>

[![Streamlit documentation with a caption in the upper left](media/visual/top-left.webp)](visual/captions.md)

[Compare caption positions and opacity →](visual/captions.md)

</div>

</div>

Copy the Python script or coding agent prompt from each guide to recreate the comparison.

[Explore all visual examples →](visual/index.md){ .md-button }

## Record your first video

Save this as `first_demo.py` in an empty folder and run `python first_demo.py`. The script opens the Python docs and clicks **Tutorial**.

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

Watch `tutorial.mp4` and keep [the editable project](projects.md) to add narration later. [Troubleshoot setup](GETTING_STARTED.md#troubleshooting).

## How Showflow works

Write the script yourself or ask a coding agent to run it. Both can save a browser project for editing or record a live session directly to MP4.

[![Two paths through Showflow. Recorder saves a reusable browser timeline. Direct capture writes video from a page, desktop or terminal. Both produce MP4 with optional GIF conversion.](media/how-showflow-works.png)](development/architecture.md)

## What do you want to record?

<div class="sf-choices" markdown>

<div markdown>

### A browser walkthrough

Drive a live page with Python or bring an existing Playwright script. Works on macOS, Windows and Linux.

[Record a browser page →](features/browser.md#bring-a-playwright-page)

</div>

<div markdown>

### A coding tutorial

Capture a real code edit and the running app side by side on a private Linux desktop.

[Record two windows →](tutorials/streamlit.md)

</div>

<div markdown>

### A terminal session

Record a command and its fix. Apple Terminal requires macOS 15 or later.

[Compare terminal demos →](tutorials/index.md#terminal-sessions)

</div>

</div>


## Use a coding agent

```text
Use Showflow to record https://docs.python.org/3/. Click Tutorial,
show the chapter list and export a silent 1080p MP4. Verify the final
frame and return the video and the editable project folder.
```

[Set up a coding agent →](agents/index.md)

## Explore further

[Compare recording settings](visual/index.md) · [Example gallery](tutorials/index.md) · [Feature guides](GUIDE.md) · [Python API](reference.md) · [GitHub](https://github.com/dataprofessor/showflow)
