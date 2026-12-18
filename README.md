# Showflow

**Record browser and desktop demos with Python.** Turn Playwright actions into editable tutorials or capture multiple windows together.

## Showflow in action

[![Saving a color change in VS Code triggers a Streamlit rerun in Chrome. The bars change from green to blue.](docs/media/streamlit.gif)](docs/media/streamlit.mp4)

Showflow records VS Code and Chrome together. Saving a new color in [app.py](examples/live/app.py) triggers a Streamlit rerun, then the pointer reveals Thursday’s and Friday’s totals.

## Use cases

Expand any example for the recording code and commands. Start with [Installation](#installation), clone the repository, and run the commands from its root. Showflow records the MP4. The [FFmpeg helper](examples/to_gif.py) makes a looping GIF at 15 fps and leaves the MP4 intact. Use fresh output filenames when repeating a recording.

### Share your product

- **Product demos** — Show how a feature works, like [comparing weekly visits on a dashboard](examples/quickstart.py).
- **Animated GIFs** — Use the [FFmpeg example](docs/GETTING_STARTED.md#how-the-readme-gif-was-made) to turn a short Showflow recording into a looping GIF for blog posts, webpages, or social media posts.

![Weekly visits rise from 1,071 to 1,408. Compare shows both weeks side by side.](docs/media/visits.gif)

<details>
<summary>Make this GIF · Compare weekly visits</summary>

**1. Prepare the example.** The [dashboard](examples/visits.html) runs locally in Chromium. No web server or account is required.

**2. Record the interaction.** Show the starting totals, switch to this week, then compare both weeks. Run the [complete script](examples/quickstart.py) shown below.

```python
from pathlib import Path
from showflow import Recorder

page = Path(__file__).with_name("visits.html")
with Recorder(resolution="1080p", fps=30) as rec:
    rec.page.set_content(page.read_text(encoding="utf-8"))
    rec.show("Weekly visits")
    rec.click("This week")
    rec.click("Compare")
rec.export("visits.mp4")
```

```sh
python examples/quickstart.py
```

**3. Convert the recording.** Open `visits.gif` and check that the comparison shows 337 additional visits.

```sh
python examples/to_gif.py visits.mp4
```

</details>

### Teach a workflow

- **Onboarding** — Guide new users through setup with a [captioned tour of the Streamlit docs](examples/plans/walkthrough.txt).
- **Coding tutorials** — Show a [VS Code edit and the resulting Streamlit chart](examples/live/capture_desktop.py) side by side.
- **Course videos** — [Reuse one browser recording](docs/GUIDE.md#reuse-an-existing-capture) to make a silent clip and a narrated lesson.

![A captioned walkthrough enters a recipient, selects Friday, and confirms a weekly traffic report.](docs/media/report.gif)

<details>
<summary>Make this GIF · Schedule a weekly report</summary>

**1. Prepare the example.** Use the [local practice form](examples/report.html). It simulates scheduling without sending email.

**2. Record the interaction.** Enable captions, fill the recipient field, and select Friday. The final assertion checks the confirmation. Run the [complete script](examples/report.py) shown below.

```python
from pathlib import Path
from showflow import Browser, Camera, Recorder

page = Path(__file__).with_name("report.html")
with Recorder(resolution="1080p", fps=30, captions=True,
              browser=Browser(theme="dark"), camera=Camera(mode="off")) as rec:
    rec.page.set_content(page.read_text(encoding="utf-8"))
    rec.fill(rec.page.get_by_label("Recipient"), "team@example.com",
             caption="Enter the team's email address.")
    rec.click("Friday", caption="Choose Friday for delivery.")
    rec.click("Schedule report", caption="Save the weekly schedule.", hold=1.8)
    assert "every Friday" in rec.page.locator("output").inner_text()
rec.export("report.mp4")
```

```sh
python examples/report.py
```

**3. Convert the recording.** Open `report.gif` to review the three captions and the confirmation.

```sh
python examples/to_gif.py report.mp4
```

</details>

### Troubleshoot issues

- **Command-line guides** — [Record a terminal session](docs/GETTING_STARTED.md#terminal-recording) showing a failed command, the fix, and the resulting output.
- **Bug reports** — Record the steps that trigger a bug using an [existing Playwright page](docs/GUIDE.md#bring-a-playwright-page).

![The VS Code terminal reports missing data for Sunday. Retrying with Friday returns 210 visits.](docs/media/terminal.gif)

<details>
<summary>Make this GIF · Diagnose a missing day</summary>

**1. Prepare the example.** Use a Linux machine or cloud instance with [terminal dependencies](docs/GETTING_STARTED.md#terminal-recording), VS Code, and X11 tools. Install the checkout with `python -m pip install .` for the terminal API. On Debian or Ubuntu, install `x11-utils` and `x11-xkb-utils` as well. Keep [visits.py](examples/terminal/visits.py) beside [visits.csv](examples/terminal/visits.csv).

**2. Record the interaction.** Preview the CSV. Use `check=False` so the expected Sunday error stays visible and the script can retry with Friday in the same shell. Run the [complete script](examples/terminal/demo.py) shown below.

```python
from pathlib import Path
from showflow import Recorder

with Recorder(fps=60) as rec:
    rec.open_editor(Path(__file__).with_name("visits.py"))
    rec.open_terminal()
    rec.run("head -n 3 visits.csv")
    rec.run("python visits.py Sunday", check=False)
    rec.run("python visits.py Friday")

rec.export("terminal.mp4")
```

```sh
python examples/terminal/demo.py
```

**3. Convert the recording.** The `--terminal` crop targets the bottom panel of this 2040 × 976 recording. Open `terminal.gif` to verify the Friday result. Omit the flag to keep the entire editor.

```sh
python examples/to_gif.py terminal.mp4 --terminal
```

</details>

## Installation

Use **Python 3.11–3.13** in a [virtual environment](docs/GETTING_STARTED.md#create-a-virtual-environment) with [FFmpeg](docs/GETTING_STARTED.md#install-ffmpeg) installed.

```sh
pip install showflow
```

For browser recordings, install Chromium with `python -m playwright install chromium`. Run `showflow doctor` to check your setup.

To get the example scripts and demo files, clone the repository with Git.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Quickstart

**Browser recordings run locally on macOS, Windows, and Linux.** From the repository root, run [`python examples/quickstart.py`](examples/quickstart.py) to create `visits.mp4`.

**Recording multiple windows** requires Linux with X11. If you use Claude Code or Codex from a Mac or Windows PC, we recommend running the desktop demo on a Linux cloud instance. A background job on that instance can keep recording and rendering even after you turn off your computer, as long as the instance stays running.

To reproduce the VS Code and Chrome demo, [prepare a Linux X11 desktop](docs/GETTING_STARTED.md#desktop-capture) and run [`python examples/live/capture_desktop.py`](examples/live/capture_desktop.py) from the repository root. The [chart_demo helper](examples/live/chart_demo.py) handles mouse and keyboard actions.

```python
from showflow import record_desktop
from chart_demo import chart_demo

with chart_demo() as demo:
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
- [Terminal recording](docs/GETTING_STARTED.md#terminal-recording) (Linux, from source until 0.1.10 ships)
- [Full guide](docs/GUIDE.md)
- [Development](docs/GETTING_STARTED.md#development)
