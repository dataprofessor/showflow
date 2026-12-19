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

<details>
<summary>Make this GIF · VS Code and Streamlit on Linux</summary>

<blockquote>

**Prompt for your coding agent**

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Follow the desktop capture guide on a private Linux X11 display. Open a
temporary green copy of the daily-visits app in desktop VS Code and its live
Streamlit chart in Chrome, side by side on the blue-green background. Check
window positions and focus before running examples/live/capture_desktop.py
from the temporary parent folder. Record the edit from #22C55E to #3A8EEE,
the rerun and the Thursday and Friday tooltips. Verify the bars turn blue.
Return take.mp4 and a looping take.gif made from that recording.
```

**Step-by-step instructions**

**1. Prepare the desktop.** [Get the examples](#get-the-examples) and follow the [Linux X11 setup](docs/GETTING_STARTED.md#desktop-capture). The script sends real clicks and keystrokes. Use a private display with both windows already positioned. The [chart helper](examples/live/chart_demo.py) adds the blue-green background.

**2. Record the edit.** Run [this script](examples/live/capture_desktop.py) from the temporary folder containing `daily-visits/app.py` with the green starting color. Replace `/path/to/showflow` with your checkout path.

```sh
python /path/to/showflow/examples/live/capture_desktop.py
```

```python
from showflow import record_desktop
from chart_demo import chart_demo

with chart_demo(background="blue-green") as demo:
    with record_desktop("take.mp4", display=demo.display, fps=60, scale=0.5):
        demo.replace_color("3A8EEE")
        demo.save()
        demo.hover("Thursday")
        demo.hover("Friday")
```

**3. Export your take.** Run `python /path/to/showflow/examples/to_gif.py take.mp4` to create `take.gif`. For the exact size and 20 fps settings used above, see the [README encoding script](examples/live/make_gif.py). It uses the bundled MP4 by default.

</blockquote>

</details>

## Why Showflow?

- **Guide the viewer.** Use natural cursor movement, automatic zoom, captions and keyboard sounds. Browser recordings default to 4K at 60 fps.
- **Reuse your work.** [Bring an existing Playwright page](docs/GUIDE.md#bring-a-playwright-page) or write a new script. Re-export editable projects without repeating clicks.
- **Work locally.** Record and [narrate with Kokoro](docs/GETTING_STARTED.md#add-local-narration) without an LLM, API key or hosted account.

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

### What can I record on my computer?

| Task | macOS | Windows | Linux |
| --- | --- | --- | --- |
| Browser pages and Playwright workflows | Yes | Yes | Yes |
| Local narration, MP4 and GIF export | Yes | Yes | Yes |
| Standalone terminal | [Apple Terminal](docs/GETTING_STARTED.md#macos) | — | [X11](docs/GETTING_STARTED.md#linux) |
| Multiple desktop windows together | — | — | [X11](docs/GETTING_STARTED.md#desktop-capture) |

A dash means native capture is unavailable. For Apple Terminal, [install from source](#get-the-examples). To reproduce the desktop demo from a Mac or Windows PC, you can use a [Linux cloud computer](#use-with-ai-coding-agents).

## Quickstart

Save this as `first_demo.py` in an empty folder. It opens the live Python documentation and clicks **Tutorial**. You only need internet access and the installation above.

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

```sh
python first_demo.py
```

Open **`tutorial.mp4`** to watch the silent 1080p video. The `narration` lines are saved in **`tutorial.project`** for later. Use a fresh folder for another take.

<details>
<summary>Add narration without recording again</summary>

<blockquote>

Download the local Kokoro model and voices once (about 115 MiB).

```sh
showflow download
```

Run this Python snippet in the folder containing `tutorial.project`. It creates `spoken.mp4` using the default voice. [Choose another voice or adjust the speed](docs/GUIDE.md#narration-and-credentials).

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

Expand **Make this GIF** for a copyable agent prompt and the recording script and **Notes** for setup details. These examples capture real application windows. The two Chromium demos use Linux X11 to include the browser controls. For just the page on any supported OS, use the [Quickstart](#quickstart).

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

</td>
</tr>
</table>

<details>
<summary>Make this GIF · Explore Showflow on PyPI</summary>

<blockquote>

**Prompt for your coding agent**

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/live/package.py on Linux X11 to record a real Chromium window
at https://pypi.org/project/showflow/. Point to the pip install command,
open Release history, then show Release files. Check that the source archive
and wheel are visible. Use examples/to_gif.py to make a looping GIF. Return
package.mp4 and package.gif.
```

**Step-by-step instructions**

**1. Prepare Chromium.** Follow [Installation](#installation), including the Chromium download. On Debian or Ubuntu, run `sudo apt install xvfb xauth libxtst6`. The [browser helper](examples/live/browser_window.py) launches Chromium in a private X11 display with a fresh profile. The page needs internet access.

**2. Record the live page.** Point to the pip command, check the release history, and open the files tab. The script dismisses optional PyPI notices in the temporary profile. Run the [complete script](examples/live/package.py) from the repository root.

```python
from showflow import record_desktop
from browser_window import browser_window

# Chromium fills the private display, with no outer wallpaper.
with browser_window("https://pypi.org/project/showflow/") as (page, mouse, display):
    for notice in (page.get_by_text("Dismiss for 7 days", exact=True).first,
                   page.get_by_role("button", name="Dismiss this notification").first):
        if notice.is_visible():
            notice.click()
    page.wait_for_timeout(800)
    with record_desktop("package.mp4", display=display, fps=30):
        mouse.move(page.get_by_text("pip install showflow", exact=True).first)
        page.wait_for_timeout(900)
        mouse.click(page.locator("#history-tab"))
        page.locator("#history").wait_for()
        page.wait_for_timeout(1300)
        mouse.click(page.locator("#files-tab"))
        page.locator("#files").wait_for()
        mouse.scroll(page.get_by_text("Release files for showflow", exact=False).first, pixels=360)
        page.locator("#files a[href*='.whl']").first.wait_for()
        page.wait_for_timeout(2200)
```

```sh
python examples/live/package.py
```

**3. Convert the recording.** Check that `package.gif` shows the source archive and wheel. The release number may change.

```sh
python examples/to_gif.py package.mp4
```

</blockquote>

</details>

<details>
<summary>Notes</summary>

<blockquote>

Chromium fills a private 1280 × 800 display, so no desktop wallpaper appears. The script opens Showflow’s live PyPI page in a fresh profile. The version and filenames may change with each release.

</blockquote>

</details>

### Teach a workflow

<table>
<tr>
<td width="42%" valign="middle">

- **Onboarding** — Guide new users through setup with a [tour of Streamlit’s installation guide](examples/live/installation.py).
- **Coding tutorials** — Show a [VS Code edit and the resulting Streamlit chart](examples/live/capture_desktop.py) side by side.
- **Course videos** — [Reuse one browser recording](docs/GUIDE.md#reuse-an-existing-capture) to make a silent clip and a narrated lesson.

</td>
<td width="58%" valign="middle">

![Chromium opens Setup and installation on docs.streamlit.io and scrolls to the pip and Streamlit commands.](docs/media/installation.gif)

</td>
</tr>
</table>

<details>
<summary>Make this GIF · Find the Streamlit installation commands</summary>

<blockquote>

**Prompt for your coding agent**

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/live/installation.py on Linux X11 to record a real Chromium
window at https://docs.streamlit.io/. Open Setup and installation and scroll
to the command block. Show pip install streamlit and streamlit hello without
running them. Use examples/to_gif.py and verify both commands are readable
in the final frames. Return installation.mp4 and installation.gif.
```

**Step-by-step instructions**

**1. Prepare Chromium.** Follow [Installation](#installation), including the Chromium download. On Debian or Ubuntu, run `sudo apt install xvfb xauth libxtst6`. The [browser helper](examples/live/browser_window.py) launches Chromium in a private X11 display with a fresh profile. The page needs internet access.

**2. Record the live page.** Click **Setup and installation** and scroll to the command block. Run the [complete script](examples/live/installation.py) from the repository root.

```python
from showflow import record_desktop
from browser_window import browser_window

# Chromium fills the private display, with no outer wallpaper.
with browser_window("https://docs.streamlit.io/") as (page, mouse, display):
    # Hide the cookie overlay in this temporary session without choosing consent.
    page.add_style_tag(content="#onetrust-consent-sdk {display:none!important}")
    with record_desktop("installation.mp4", display=display, fps=30):
        page.wait_for_timeout(900)
        mouse.click(page.get_by_text("Setup and installation", exact=True).first)
        title = page.get_by_role("heading", name="Install Streamlit", exact=True)
        title.wait_for()
        page.wait_for_timeout(1200)
        mouse.scroll(title)
        commands = page.locator("pre").filter(has_text="pip install streamlit").first
        mouse.move(commands)
        assert "streamlit hello" in commands.inner_text()
        page.wait_for_timeout(2300)
```

```sh
python examples/live/installation.py
```

**3. Convert the recording.** Look for `pip install streamlit` and `streamlit hello` in `installation.gif`.

```sh
python examples/to_gif.py installation.mp4
```

</blockquote>

</details>

<details>
<summary>Notes</summary>

<blockquote>

Chromium fills a private 1280 × 800 display. The walkthrough shows where to find `pip install streamlit` and `streamlit hello` without running either command. The script hides the cookie banner for this session and leaves consent settings unchanged.

</blockquote>

</details>

### Troubleshoot issues

<table>
<tr>
<td width="42%" valign="middle">

- **Command-line guides** — Record a standalone terminal session showing a failed command, the fix, and the resulting output.
- **Bug reports** — Record the steps that trigger a bug using an [existing Playwright page](docs/GUIDE.md#bring-a-playwright-page).

#### macOS · Apple Terminal and zsh

</td>
<td width="58%" valign="middle">

![Apple Terminal runs the Sunday query, lists the available weekdays, and returns 210 visits for Friday.](docs/media/mac-terminal.gif)

</td>
</tr>
</table>

<details>
<summary>Make this GIF · Apple Terminal</summary>

<blockquote>

**Prompt for your coding agent**

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow. On
macOS 15 or later, run mac.py from examples/terminal to record a dedicated
Apple Terminal window using zsh. Show the failed Sunday lookup, inspect
visits.csv and retry with Friday. Frame the recording with frame_terminal.py
using a Sequoia wallpaper I supply. Ask for the image if missing. Convert
mac-demo.mp4 with examples/to_gif.py. Check that Friday shows 210 visits and
return mac-demo.mp4 and mac-demo.gif.
```

**Step-by-step instructions**

**1. Prepare a Mac.** Use macOS 15 or later with Xcode Command Line Tools, Python 3.11–3.13, and [FFmpeg](docs/GETTING_STARTED.md#install-ffmpeg). From the cloned repository, install the checkout for native Terminal support. Allow Screen Recording for the launching app in System Settings if prompted.

```sh
python -m pip install .
python -m playwright install chromium
cd examples/terminal
```

The GIF uses macOS 26. For a similar look, choose Dark appearance and set the default Terminal profile to 15 pt Menlo, white text on charcoal, and 104 columns by 24 rows. The [demo recording setup](docs/GETTING_STARTED.md#macos) uses a Python virtual environment and a short zsh prompt.

**2. Run the [example](examples/terminal/mac.py).** Showflow opens a dedicated Apple Terminal window. ScreenCaptureKit records that window while zsh runs the queries in the current directory. Leave the window open until export finishes.

```python
"""Run from examples/terminal on macOS 15+."""
import sys
from showflow import Recorder

if sys.platform != "darwin":
    raise SystemExit("This example requires Apple Terminal on macOS.")

with Recorder(environment="macos", fps=30) as rec:
    rec.open_terminal(shell="zsh")
    missing = rec.run("python3 visits.py Sunday", check=False)
    assert missing.returncode == 1 and "No data for Sunday" in missing.stdout
    rec.run("cat visits.csv")
    result = rec.run("python3 visits.py Friday")
    assert result.stdout.strip() == "Friday: 210 visits", repr(result.stdout)
rec.export("mac-terminal.mp4")
```

```sh
python mac.py
```

**3. Add a wallpaper and export.** The [framing helper](examples/terminal/frame_terminal.py) adds the wallpaper and shadow after capture. This GIF uses the macOS Sequoia wallpaper. Supply your own local JPEG or PNG in place of the example path. The wallpaper file is not bundled.

```sh
python frame_terminal.py mac-terminal.mp4 mac-demo.mp4 --background "$HOME/Pictures/Sequoia.jpg" --trim 0.87
python ../to_gif.py mac-demo.mp4
```

To keep the window alone, run `python ../to_gif.py mac-terminal.mp4 --hold 2` instead. Adjust the startup trim to suit your recording.

</blockquote>

</details>

<details>
<summary>Notes</summary>

<blockquote>

ScreenCaptureKit recorded the Apple Terminal window on macOS 26. We tinted the title bar slightly and made the close button solid red before adding the Sequoia wallpaper and shadow. You can use your own wallpaper or export the window alone.

</blockquote>

</details>

<details>
<summary>Linux · GNOME Terminal and Bash on Ubuntu 24.04 LTS</summary>

<blockquote>

<table>
<tr>
<td width="42%" valign="middle">

- **Diagnose the error** — Run the Sunday query in GNOME Terminal and check [the CSV](examples/terminal/visits.csv) for available days.
- **Verify the fix** — Retry with Friday and confirm the result is 210 visits.

</td>
<td width="58%" valign="middle">

![GNOME Terminal over Ubuntu’s purple Noble Numbat wallpaper. Bash reports missing Sunday data, lists the CSV and returns 210 visits for Friday.](docs/media/ubuntu-terminal.gif)

</td>
</tr>
</table>

<details>
<summary>Make this GIF · Ubuntu GNOME Terminal</summary>

<blockquote>

**Prompt for your coding agent**

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/terminal/ubuntu.py on Ubuntu 24.04 with a private X11 display.
Record real Bash commands in GNOME Terminal over the default Noble Numbat
wallpaper. Show the Sunday error, list visits.csv and retry with Friday. Use
examples/to_gif.py and check that the toolbar icons render and Friday shows
210 visits. Return ubuntu-terminal.mp4 and a looping ubuntu-terminal.gif.
```

**Step-by-step instructions**

**1. Prepare Ubuntu 24.04 LTS.** Follow [Installation](#installation) and run these commands from the repository root. The [session helper](examples/terminal/gnome_session.py) starts a separate 1280 × 720 display with its own settings.

```sh
sudo apt update
sudo apt install gnome-terminal mutter yaru-theme-gtk yaru-theme-icon fonts-ubuntu \
  ubuntu-wallpapers ubuntu-wallpapers-noble librsvg2-common xvfb xauth dbus-x11 libgl1-mesa-dri
python -m pip install python-xlib
```

**2. Record the session.** The [script](examples/terminal/ubuntu.py) checks the exit status of each command. The Sunday query fails because the [CSV](examples/terminal/visits.csv) only contains weekdays. To try another wallpaper, change `background` to a local image path.

```python
from os import environ
from showflow import record_desktop
from gnome_session import terminal

with terminal(background="/usr/share/backgrounds/warty-final-ubuntu.png") as run:
    with record_desktop("ubuntu-terminal.mp4", display=environ["DISPLAY"], fps=30):
        for command, expected in [
            ("python3 visits.py Sunday", 1),
            ("cat visits.csv", 0),
            ("python3 visits.py Friday", 0),
        ]:
            if run(command) != expected:
                raise RuntimeError(f"Unexpected exit status for {command}")
```

**3. Run the script and export the GIF.** Check that the final query prints `Friday: 210 visits`.

```sh
python examples/terminal/ubuntu.py
python examples/to_gif.py ubuntu-terminal.mp4
```

</blockquote>

</details>

<details>
<summary>Notes</summary>

<blockquote>

Showflow recorded GNOME Terminal and Ubuntu’s default Noble Numbat wallpaper together on a private X11 display. Mutter manages the window and Yaru styles the controls. The demo uses a short Bash prompt and 19 pt Ubuntu Mono for readability.

</blockquote>

</details>

</blockquote>

</details>

<details>
<summary>Linux · Xfce Terminal and Bash on Debian 13</summary>

<blockquote>

<table>
<tr>
<td width="42%" valign="middle">

- **Reproduce the issue** — Run the [weekday lookup](examples/terminal/visits.py) for Sunday in Xfce Terminal.
- **Check the output** — Inspect the CSV and rerun the command for Friday to confirm 210 visits.

</td>
<td width="58%" valign="middle">

![Xfce Terminal floats over a blue desktop. Bash reports missing data for Sunday. After checking visits.csv, the Friday query returns 210 visits.](docs/media/terminal.gif)

</td>
</tr>
</table>

<details>
<summary>Make this GIF · Diagnose a missing day</summary>

<blockquote>

**Prompt for your coding agent**

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/terminal/cli.py on Debian 13 with a private X11 display. Record
Bash in a floating Xfce Terminal window over the blue Xfce wallpaper. Show
the Sunday error, inspect visits.csv and retry with Friday. Use
examples/to_gif.py and check that the window controls and Friday result of
210 visits are visible. Return terminal.mp4 and a looping terminal.gif.
```

**Step-by-step instructions**

**1. Set up Xfce Terminal.** After [Installation](#installation), run these commands on Debian or Ubuntu. The [session helper](examples/terminal/xfce_session.py) opens Xfce Terminal on a private 1280 × 720 display. The demo uses Xfce Terminal 1.1.4 and Xfwm4 4.20.0 with the `Default-hdpi` theme.

```sh
sudo apt install xfce4-terminal xfwm4 xfconf xfdesktop4-data xvfb xauth dbus-daemon libxtst6 fonts-dejavu-core
python -m pip install python-xlib
```

**2. Record the diagnosis.** Run the [script](examples/terminal/cli.py) from the repository root. The first [query](examples/terminal/visits.py) fails because [the CSV](examples/terminal/visits.csv) covers weekdays only. The script checks each exit status, prints the file, and retries with Friday.

```python
from os import environ
from showflow import record_desktop
from xfce_session import terminal

with terminal(background="/usr/share/backgrounds/xfce/xfce-blue.jpg") as run:
    with record_desktop("terminal.mp4", display=environ["DISPLAY"], fps=30):
        for command, expected in [
            ("python visits.py Sunday", 1),
            ("cat visits.csv", 0),
            ("python visits.py Friday", 0),
        ]:
            if run(command) != expected:
                raise RuntimeError(f"Unexpected exit status for {command}")
```

```sh
python examples/terminal/cli.py
```

**3. Convert the recording.** To change the wallpaper, set `background` to a local JPEG or PNG before running the script. The GIF includes the entire desktop.

```sh
python examples/to_gif.py terminal.mp4
```

Open `terminal.gif` and check that the last command prints `Friday: 210 visits`.

</blockquote>

</details>

<details>
<summary>Notes</summary>

<blockquote>

Showflow recorded Xfce Terminal and Xfce’s blue wallpaper together on Debian 13 (Trixie). Xfwm4 drew the title bar, window controls and shadow during capture.

</blockquote>

</details>

</blockquote>

</details>

## Use with AI coding agents

Copy a prompt from any **Make this GIF** section into Codex or Claude Code, or describe your own recording. Give it a public URL, the outcome you want and the output format.

> Use Showflow to record the official Python documentation at https://docs.python.org/3/. Open Tutorial, show the chapter list and export a silent 1080p MP4. Check the final frame and return the video.

For multi-window demos, choose a Linux environment that can run X11, VS Code and Chrome. The apps run on that computer. A background job can continue after you turn off your laptop if the remote instance stays active. See [agent tools](docs/GUIDE.md#intent-and-agent-tools) and [desktop setup](docs/GETTING_STARTED.md#desktop-capture).

## Explore

- [Setup and troubleshooting](docs/GETTING_STARTED.md#troubleshooting)
- [Playwright integration](docs/GUIDE.md#bring-a-playwright-page)
- [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial)
- [Terminal recording](docs/GETTING_STARTED.md#terminal-recording)
- [Full guide](docs/GUIDE.md)

## Contributing

Read the [contribution guide](CONTRIBUTING.md) or explore the [roadmap](https://github.com/dataprofessor/showflow/issues/5).

## License

[MIT](LICENSE) · [Third-party notices](THIRD_PARTY.md)
