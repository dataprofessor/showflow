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

[Record your first video](GETTING_STARTED.md){ .md-button .md-button--primary }
[Explore tutorials →](tutorials/index.md){ .sf-link }

</div>

<div class="sf-demo" markdown>

[![VS Code changes the color of a Streamlit chart in Chrome](media/streamlit.gif)](tutorials/streamlit.md)

[Make this GIF →](tutorials/streamlit.md) &nbsp; VS Code + Streamlit

</div>

</div>

## Install Showflow

Use [Python 3.11–3.13 and FFmpeg](GETTING_STARTED.md#installation) in a virtual environment. Local recording needs no API key.

```sh
pip install showflow
python -m playwright install chromium
showflow doctor
```

[Follow the Quickstart](GETTING_STARTED.md#quickstart) · [Add narration](GETTING_STARTED.md#add-local-narration) · [Use a coding agent](GUIDE.md#intent-and-agent-tools)

## What do you want to record?

<div class="sf-choices" markdown>

<div markdown>

### A browser walkthrough

Drive a live page with Python or bring an existing Playwright script. Works on macOS, Windows and Linux.

[Record a browser page →](GUIDE.md#bring-a-playwright-page)

</div>

<div markdown>

### A coding tutorial

Capture a real code edit and the running app side by side on a private Linux desktop.

[Record two windows →](tutorials/streamlit.md)

</div>

<div markdown>

### A terminal session

Show a command, diagnose an error and verify the fix in Apple Terminal, GNOME Terminal or Xfce.

[Compare terminal demos →](tutorials/index.md#terminal-sessions)

</div>

</div>
