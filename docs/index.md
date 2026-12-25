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

[Showflow on PyPI](https://pypi.org/project/showflow/){ .sf-version } &nbsp; [View on GitHub →](https://github.com/dataprofessor/showflow){ .sf-repo }

Use [Python 3.11–3.13 and FFmpeg with FFprobe](GETTING_STARTED.md#installation) in a virtual environment. Local recording needs no API key.

```sh
pip install showflow
python -m playwright install chromium
showflow doctor
```

**Showflow 0.1.15** · [Choose a Dock style](features/desktop.md#dock-styles) · [Install a recording skill and check tutorial transitions](agents/skills.md).

**Showflow 0.1.13** · [Compare six caption themes](features/captions.md#themes-and-previews), [time captions and export subtitles](features/captions.md#timing-and-subtitles) or [reuse a series configuration](features/captions.md#reuse-settings-across-a-series).

**Browser tools** · [Rehearse a walkthrough](features/verification.md#rehearse-and-check-a-walkthrough), [fit the page automatically](features/camera.md#automatic-page-zoom) and [retake one scene](features/verification.md#record-a-replacement-scene).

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

## How Showflow works

Write the script yourself or ask a coding agent to run it. Both can save a browser project for editing or record a live session directly to MP4.

[![Two paths through Showflow. Recorder saves a reusable browser timeline. Direct capture writes video from a page, desktop or terminal. Both produce MP4 with optional GIF conversion.](media/how-showflow-works.png)](development/architecture.md)

## Explore Showflow

Choose a real recording to recreate or compare settings side by side. Each guide includes Python code and a prompt for your coding agent.

### What do you want to record?

<div class="sf-choices" markdown>

<div markdown>

[![Chromium opens the Streamlit installation guide](media/installation.gif)](tutorials/installation.md)

**Browser walkthrough**

Find Streamlit’s install commands in Chromium on Linux, or [bring your own Playwright page](features/browser.md#bring-a-playwright-page) on any supported OS.

[View browser tutorial →](tutorials/installation.md)

</div>

<div markdown>

[![A chart changes in Chrome after a VS Code edit](media/streamlit.gif)](tutorials/streamlit.md)

**Coding tutorial**

Edit a Streamlit app in VS Code and watch the chart update in Chrome on a Linux desktop.

[View coding tutorial →](tutorials/streamlit.md)

</div>

<div markdown>

[![A weekday lookup in Apple Terminal](media/mac-terminal.gif)](tutorials/mac-terminal.md)

**Terminal session**

Trace a failed lookup in Apple Terminal on macOS 15+ or [see the Linux demos](tutorials/index.md#terminal-sessions).

[View terminal tutorial →](tutorials/mac-terminal.md)

</div>

</div>

<span id="visual-examples"></span>

### Customize your recording

<div class="sf-choices" markdown>

<div markdown>

<video controls muted playsinline preload="metadata" aria-label="Smart zoom follows a click on the Streamlit docs" poster="media/visual/smart.webp" src="media/visual/smart.mp4"></video>

**Cursor and camera**

Compare pointer speeds and see how the camera zooms in on a click.

[Compare cursor and camera →](visual/motion.md)

</div>

<div markdown>

<video controls muted playsinline preload="metadata" aria-label="A browser window on a gradient background" poster="media/visual/gradient.webp" src="media/visual/gradient.mp4"></video>

**Appearance**

Try light and dark themes, change the background or adjust the space around the browser.

[Compare appearance →](visual/appearance.md)

</div>

<div markdown>

<video controls muted playsinline preload="metadata" aria-label="A caption at the top left of the browser" poster="media/visual/top-left.webp" src="media/visual/top-left.mp4"></video>

**Captions**

Move captions around the screen and adjust opacity to keep the page readable.

[Compare captions →](visual/captions.md)

</div>

</div>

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

## Use a coding agent

```text
Use Showflow to record https://docs.python.org/3/. Click Tutorial,
show the chapter list and export a silent 1080p MP4. Verify the final
frame and return the video and the editable project folder.
```

[Set up a coding agent →](agents/index.md)

## Explore further

[Compare recording settings](visual/index.md) · [Example gallery](tutorials/index.md) · [Feature guides](GUIDE.md) · [Python API](reference.md) · [GitHub](https://github.com/dataprofessor/showflow)
