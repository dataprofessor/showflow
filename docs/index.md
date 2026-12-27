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

[Install and record your first video](GETTING_STARTED.md#installation){ .md-button .md-button--primary }

[Explore tutorials →](tutorials/index.md){ .sf-link }
[Visual Examples →](visual/index.md){ .sf-link }
[Use a coding agent →](agents/index.md){ .sf-link }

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
python -m pip install showflow
python -m playwright install chromium
showflow doctor
```

Once `showflow doctor` passes, [record a browser demo](GETTING_STARTED.md#quickstart) on macOS, Windows or Linux. For VS Code beside a browser, [check your computer](desktop-setup.md#managed-windows) for Linux X11 or the 0.1.17 Mac and Windows preview. [Compare window layouts](visual/layouts.md).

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

## Record your first video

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

<video controls muted playsinline preload="none" aria-label="Quickstart recording of the Python tutorial" poster="media/quickstart.webp" src="media/quickstart.mp4"></video>

**Expected result** · 1080p at 30 fps. Watch the pointer select **Tutorial** and the chapter list appear.

</div>

</div>

Open **tutorial.mp4** in the folder where you ran the command. Showflow also saves the editable project in `tutorial.project`. [Keep this folder](projects.md) if you want to change the timing, captions or speech later.

**Try another take** with a new project name and output filename. To change only the voice or captions, reuse the existing project.

[Add a voiceover](tutorials/voiceover.md) · [Record your own site](features/browser.md) · [Compare recording methods](methods.md)

## Use a coding agent

```text
Use Showflow to record https://docs.python.org/3/. Click Tutorial,
show the chapter list and export a silent 1080p MP4. Verify the final
frame and return the video and the editable project folder.
```

[Set up a coding agent →](agents/index.md)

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

## Explore further

[Compare recording settings](visual/index.md) · [Example gallery](tutorials/index.md) · [Feature guides](GUIDE.md) · [Python API](reference.md) · [GitHub](https://github.com/dataprofessor/showflow)
