# Showflow

[![PyPI version](https://img.shields.io/pypi/v/showflow.svg)](https://pypi.org/project/showflow/)
[![Python versions](https://img.shields.io/pypi/pyversions/showflow.svg)](https://pypi.org/project/showflow/)
[![Checks](https://github.com/dataprofessor/showflow/actions/workflows/ci.yml/badge.svg)](https://github.com/dataprofessor/showflow/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Turn Python scripts into polished screencasts.** Record a product demo, teach a workflow or show how to reproduce a bug. Capture a browser walkthrough once, then export a silent clip and a narrated lesson from the same project.

[Install](#installation) · [Quickstart](#quickstart) · [Use cases](#use-cases) · [Coding agents](#use-with-ai-coding-agents) · [Guide](docs/GUIDE.md)

## Showflow in action

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from green to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

The bars change from green to blue as VS Code saves [app.py](examples/live/app.py) and Streamlit reruns in Chrome. [Watch the 60 fps MP4](docs/media/streamlit.mp4).

This side-by-side recording uses Linux. For a first recording on macOS, Windows or Linux, try the [browser Quickstart](#quickstart).

[Make this GIF →](https://dataprofessor.github.io/showflow/tutorials/streamlit/)

[Watch a narrated walkthrough with captions](https://dataprofessor.github.io/showflow/media/aurora-workflow.mp4) · 67 seconds from opening the VS Code terminal to updating a live Streamlit chart.

## Installation

Use [Python 3.11–3.13 in a virtual environment](docs/GETTING_STARTED.md#create-a-virtual-environment) with [FFmpeg and FFprobe](docs/GETTING_STARTED.md#install-ffmpeg).

```sh
pip install showflow
```

For the browser Quickstart, install Chromium and check your setup.

```sh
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

### Install the recording skill

Run `showflow skills` from the project root. The links follow upgrades in that Python environment. For all projects use `showflow skills --global`. Coding agents can add `--yes` after you authorize installation. [See the setup and review guide](docs/agents/skills.md).

> Use showflow-record to teach a beginner how to run this project locally. Show acquisition, setup, launch and the actual URL. Verify the result on screen and flag anything a viewer would have to guess.

### What can I record on my computer?

| Task | macOS | Windows | Linux |
| --- | --- | --- | --- |
| Browser pages and Playwright workflows | Yes | Yes | Yes |
| Local narration, MP4 and GIF export | Yes | Yes | Yes |
| Standalone terminal | [Apple Terminal](docs/GETTING_STARTED.md#macos) | — | [X11](docs/GETTING_STARTED.md#linux) |
| VS Code beside a browser | Preview | Preview | [X11](docs/GETTING_STARTED.md#desktop-capture) |

Run `showflow capabilities` to check [managed window support](docs/desktop-setup.md#managed-windows) on your computer.

A dash means native capture is unavailable in 0.1.20. Apple Terminal requires macOS 15 or later and Showflow 0.1.10 or later. To reproduce the desktop demo from a Mac or Windows PC, you can use a [Linux cloud computer](#use-with-ai-coding-agents).

## Why Showflow?

- **Guide the viewer.** Use natural cursor movement, automatic zoom, [instructional captions and subtitle exports](https://dataprofessor.github.io/showflow/features/captions/) and keyboard sounds. Browser recordings default to 4K at 60 fps.
- **Reuse your work.** [Bring an existing Playwright page](docs/features/browser.md#bring-a-playwright-page) or write a new script. Re-export editable projects without repeating clicks.
- **Work locally.** Record and [narrate with Kokoro](docs/GETTING_STARTED.md#add-local-narration) without an LLM, API key or hosted account.

## How Showflow works

Write a Python script yourself or describe the demo to an AI coding agent that writes and runs it for you. Either way, you can choose between two recording paths.

![Showflow’s editable browser project and direct capture paths both produce MP4 video, with optional GIF conversion.](docs/media/how-showflow-works.png)

- **Editable project** — Use `Recorder` for a browser walkthrough. Showflow saves the frames and timing in a `.project` folder so you can add narration or change captions later without repeating the clicks.
- **Direct capture** — Record a Playwright page, a Linux desktop or a terminal session straight to MP4 when you only need the finished video.

## Quickstart

Save this as `first_demo.py` in an empty folder. It opens the live Python documentation and clicks **Tutorial**. You only need internet access and the installation above.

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

```sh
python first_demo.py
```

### What does Showflow save?

This browser example creates two outputs in your working folder.

- **`tutorial.mp4`** is the silent 1080p video you can watch or share. You choose its filename in `rec.export()`.
- **`tutorial.project/`** is the editable project folder. It stores the captured frames, scene timing and narration text. The name comes from the first argument to `Recorder`, so `Recorder("my_demo")` creates `my_demo.project/`.

Keep the entire project folder to [export another version](docs/features/export.md#reuse-an-existing-capture) with narration or a different resolution without repeating the browser actions. Use a fresh folder for another take.

<details>
<summary>Add captions without recording again</summary>

Reuse the Quickstart narration as on-screen text. Captions start at the bottom left with 42% background transparency. The example below shows the default on a Streamlit documentation tour.

![A caption at the bottom left follows a click on Setup and installation.](docs/media/caption-default.gif)

```python
from showflow import Project

Project.load("tutorial").export("captioned.mp4", captions="narration")
```

[Recreate the tour and compare caption positions](https://dataprofessor.github.io/showflow/visual/captions/)

</details>

<details>
<summary>Add narration without recording again</summary>

<blockquote>

Download the local Kokoro model and voices once (about 115 MiB).

```sh
showflow download
```

Run this Python snippet in the folder containing `tutorial.project`. It creates `spoken.mp4` using the default voice. [Choose another voice or adjust the speed](docs/features/narration.md#narration-and-credentials).

```python
from showflow import Project

Project.load("tutorial").export("spoken.mp4", narration=True)
```

</blockquote>

</details>

<details>
<summary>Export an animated GIF</summary>

<blockquote>

With FFmpeg on your PATH, run this in the same folder. It creates a silent, looping `tutorial.gif` for a blog, webpage or social post and keeps the MP4 intact.

```sh
ffmpeg -n -i tutorial.mp4 -filter_complex "fps=15,scale=960:-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" -loop 0 tutorial.gif
```

</blockquote>

</details>

### Get the examples

<details>
<summary>Clone the repository for the demos below</summary>

<blockquote>

The Quickstart works with the PyPI package alone. For the full examples, clone the repository and start in its root unless a step specifies another folder.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

To use features available only in the checkout, run `python -m pip install .` in your active virtual environment.

</blockquote>

</details>

## Use cases

Each **Make this GIF →** link opens a tutorial with an agent prompt, setup instructions, recording code and notes. These examples capture real application windows. The two Chromium demos use Linux X11 to include the browser controls. For just the page on any supported OS, use the [Quickstart](#quickstart).

[Get the examples](#get-the-examples) before running the scripts. The [GIF helper](examples/to_gif.py) keeps the original MP4. Use fresh output filenames for each take.

### Share your product

<table>
<tr>
<td width="42%" valign="middle">

- **Product demos** — Show how a feature works, like [finding Showflow’s release files on PyPI](examples/live/package.py).
- **Animated GIFs** — Use the [FFmpeg example](docs/GETTING_STARTED.md#how-the-readme-gif-was-made) to turn a short Showflow recording into a looping GIF for blog posts, webpages, or social media posts.

</td>
<td width="58%" valign="middle">

![Chromium shows the Showflow install command on PyPI, then opens Release history and Release files.](docs/media/package.gif)

[Make this GIF →](https://dataprofessor.github.io/showflow/tutorials/package/)

</td>
</tr>
</table>

### Teach a workflow

<table>
<tr>
<td width="42%" valign="middle">

- **Onboarding** — Guide new users through setup with a [tour of Streamlit’s installation guide](examples/live/installation.py).
- **Coding tutorials** — Show a [VS Code edit and the resulting Streamlit chart](examples/live/capture_desktop.py) side by side.
- **Course videos** — [Reuse one browser recording](docs/features/export.md#reuse-an-existing-capture) to make a silent clip and a narrated lesson.

</td>
<td width="58%" valign="middle">

![Chromium opens Setup and installation on docs.streamlit.io and scrolls to the pip and Streamlit commands.](docs/media/installation.gif)

[Make this GIF →](https://dataprofessor.github.io/showflow/tutorials/installation/)

</td>
</tr>
</table>

### Troubleshoot issues

<table>
<tr>
<td width="42%" valign="middle">

#### macOS · Apple Terminal and zsh

- **Command-line guides** — Record a standalone terminal session showing a failed command, the fix, and the resulting output.
- **Bug reports** — Record the steps that trigger a bug using an [existing Playwright page](docs/features/browser.md#bring-a-playwright-page).

</td>
<td width="58%" valign="middle">

![Apple Terminal runs the Sunday query, lists the available weekdays, and returns 210 visits for Friday.](docs/media/mac-terminal.gif)

[Make this GIF →](https://dataprofessor.github.io/showflow/tutorials/mac-terminal/)

</td>
</tr>
</table>

<table>
<tr>
<td width="42%" valign="middle">

#### Linux · GNOME Terminal and Bash on Ubuntu 24.04 LTS

- **Diagnose the error** — Run the Sunday query in GNOME Terminal and check [the CSV](examples/terminal/visits.csv) for available days.
- **Verify the fix** — Retry with Friday and confirm the result is 210 visits.

</td>
<td width="58%" valign="middle">

![GNOME Terminal over Ubuntu’s purple Noble Numbat wallpaper. Bash reports missing Sunday data, lists the CSV and returns 210 visits for Friday.](docs/media/ubuntu-terminal.gif)

[Make this GIF →](https://dataprofessor.github.io/showflow/tutorials/ubuntu-terminal/)

</td>
</tr>
</table>

<table>
<tr>
<td width="42%" valign="middle">

#### Linux · Xfce Terminal and Bash on Debian 13

- **Reproduce the issue** — Run the [weekday lookup](examples/terminal/visits.py) for Sunday in Xfce Terminal.
- **Check the output** — Inspect the CSV and rerun the command for Friday to confirm 210 visits.

</td>
<td width="58%" valign="middle">

![Xfce Terminal floats over a blue desktop. Bash reports missing data for Sunday. After checking visits.csv, the Friday query returns 210 visits.](docs/media/terminal.gif)

[Make this GIF →](https://dataprofessor.github.io/showflow/tutorials/terminal/)

</td>
</tr>
</table>

## Use with AI coding agents

[Guarded browser sessions](docs/agents/browser.md) let an agent inspect approved pages and verify clicks. Sign in privately to reuse a local profile. Financial actions are prohibited.

**1. Install Showflow.** Copy the [installation prompt](#installation) into your coding agent.

**2. Record a demo.** Use the prompt below, pick one from the [recording tutorials](https://dataprofessor.github.io/showflow/tutorials/) or describe your own recording. Include a public URL, the outcome you want and the output format.

> Use Showflow to record the official Python documentation at https://docs.python.org/3/. Open Tutorial, show the chapter list and export a silent 1080p MP4. Check the final frame and return the video.

For multi-window demos, choose a Linux environment that can run X11, VS Code and Chrome. The apps run on that computer. A background job can continue after you turn off your laptop if the remote instance stays active. See [agent tools](docs/agents/tools.md#intent-and-agent-tools) and [desktop setup](docs/GETTING_STARTED.md#desktop-capture).

## Explore

- [Setup and troubleshooting](docs/GETTING_STARTED.md#troubleshooting)
- [Playwright integration](docs/features/browser.md#bring-a-playwright-page)
- [Desktop tutorials](docs/features/desktop.md#planning-and-recording-a-coding-tutorial)
- [Terminal recording](docs/GETTING_STARTED.md#terminal-recording)
- [Full guide](docs/GUIDE.md)

## Contributing

Read the [contribution guide](CONTRIBUTING.md) or explore the [roadmap](https://github.com/dataprofessor/showflow/issues/5).

## License

[MIT](LICENSE) · [Third-party notices](THIRD_PARTY.md)
