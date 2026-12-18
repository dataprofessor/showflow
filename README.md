# Showflow

**Record browser and desktop demos with Python.** Turn Playwright actions into editable tutorials or capture multiple windows together.

## Showflow in action

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from green to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

Showflow records VS Code and Chrome together. Saving a new color in [app.py](examples/live/app.py) triggers a Streamlit rerun, then the pointer reveals Thursday’s and Friday’s totals.

## Installation

Use **Python 3.11–3.13** in a [virtual environment](docs/GETTING_STARTED.md#create-a-virtual-environment) with [FFmpeg](docs/GETTING_STARTED.md#install-ffmpeg) installed.

```sh
pip install showflow
```

For browser recordings, install Chromium with `python -m playwright install chromium`. Run `showflow doctor` to check your setup.

### Record your first video

Save this as `first_demo.py` in an empty folder and run `python first_demo.py`. It records the live Python tutorial page on macOS, Windows or Linux. You can skip Git for this example.

```python
"""Walk through the Python tutorial on the official documentation site."""
from showflow import Browser, Recorder

with Recorder("tutorial", resolution="1080p", fps=30, browser=Browser(name="none")) as rec:
    rec.open("https://docs.python.org/3/tutorial/index.html")
    rec.click(rec.page.locator('a[href="appetite.html"]:visible').first,
              narration="Open the first chapter of the Python tutorial.")
    rec.page.wait_for_url("**/tutorial/appetite.html")
    rec.show(rec.page.locator("h1").first,
             narration="The first chapter introduces what Python can do.")
rec.export("tutorial.mp4")
```

Open `tutorial.mp4` and keep `tutorial.project` to [add narration without recording again](docs/GETTING_STARTED.md#add-local-narration). For another take, use a fresh folder.

### Get the examples

To get the example scripts and demo files, clone the repository with Git.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Use cases

Expand **Make this GIF** for code and commands or **Notes** for recording details. Start with [Installation](#installation), clone the repository, and run the commands from its root. Showflow records the MP4. The [FFmpeg helper](examples/to_gif.py) makes a looping GIF at 15 fps and leaves the MP4 intact. Use fresh output filenames when repeating a recording.

These GIFs capture real application windows on Linux and macOS. For a browser-only recording on macOS, Windows, or Linux, try the [Quickstart](#quickstart).

### Share your product

- **Product demos** — Show how a feature works, like [finding Showflow’s release files on PyPI](examples/live/package.py).
- **Animated GIFs** — Use the [FFmpeg example](docs/GETTING_STARTED.md#how-the-readme-gif-was-made) to turn a short Showflow recording into a looping GIF for blog posts, webpages, or social media posts.

![Chromium shows the Showflow install command on PyPI, then opens Release history and Release files.](docs/media/package.gif)

<details>
<summary>Make this GIF · Explore Showflow on PyPI</summary>

<blockquote>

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

- **Onboarding** — Guide new users through setup with a [tour of Streamlit’s installation guide](examples/live/installation.py).
- **Coding tutorials** — Show a [VS Code edit and the resulting Streamlit chart](examples/live/capture_desktop.py) side by side.
- **Course videos** — [Reuse one browser recording](docs/GUIDE.md#reuse-an-existing-capture) to make a silent clip and a narrated lesson.

![Chromium opens Setup and installation on docs.streamlit.io and scrolls to the pip and Streamlit commands.](docs/media/installation.gif)

<details>
<summary>Make this GIF · Find the Streamlit installation commands</summary>

<blockquote>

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

- **Command-line guides** — Record a standalone terminal session showing a failed command, the fix, and the resulting output.
- **Bug reports** — Record the steps that trigger a bug using an [existing Playwright page](docs/GUIDE.md#bring-a-playwright-page).

#### macOS · Apple Terminal and zsh

![Apple Terminal runs the Sunday query, lists the available weekdays, and returns 210 visits for Friday.](docs/media/mac-terminal.gif)

<details>
<summary>Make this GIF · Apple Terminal</summary>

<blockquote>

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

#### Linux · GNOME Terminal and Bash on Ubuntu 24.04 LTS

![GNOME Terminal over Ubuntu’s purple Noble Numbat wallpaper. Bash reports missing Sunday data, lists the CSV and returns 210 visits for Friday.](docs/media/ubuntu-terminal.gif)

<details>
<summary>Make this GIF · Ubuntu GNOME Terminal</summary>

<blockquote>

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

#### Linux · Xfce Terminal and Bash on Debian 13

![Xfce Terminal floats over a blue desktop. Bash reports missing data for Sunday. After checking visits.csv, the Friday query returns 210 visits.](docs/media/terminal.gif)

<details>
<summary>Make this GIF · Diagnose a missing day</summary>

<blockquote>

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

## Quickstart

**Browser recordings run locally on macOS, Windows, and Linux.** From the repository root, run [`python examples/quickstart.py`](examples/quickstart.py) to record the official Python tutorial as `tutorial.mp4`.

**Recording multiple windows** requires Linux with X11. If you use Claude Code or Codex from a Mac or Windows PC, we recommend running the desktop demo on a Linux cloud instance. A background job on that instance can keep recording and rendering even after you turn off your computer, as long as the instance stays running.

To reproduce the VS Code and Chrome demo, [prepare a Linux X11 desktop](docs/GETTING_STARTED.md#desktop-capture) and run [`python examples/live/capture_desktop.py`](examples/live/capture_desktop.py) from the repository root. The [chart_demo helper](examples/live/chart_demo.py) sets the blue-green desktop gradient and drives the mouse and keyboard. Omit `background` to keep the existing desktop.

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

Showflow writes [the 60 fps recording](docs/media/streamlit.mp4) to `take.mp4`.

## Explore

- [Setup and troubleshooting](docs/GETTING_STARTED.md)
- [Playwright integration](docs/GUIDE.md#bring-a-playwright-page)
- [Desktop tutorials](docs/GUIDE.md#planning-and-recording-a-coding-tutorial)
- [Terminal recording](docs/GETTING_STARTED.md#terminal-recording) (macOS and Linux, from source until 0.1.10 ships)
- [Full guide](docs/GUIDE.md)
- [Contributing](CONTRIBUTING.md) and [development setup](docs/GETTING_STARTED.md#development)
- [Roadmap](https://github.com/dataprofessor/showflow/issues/5)
