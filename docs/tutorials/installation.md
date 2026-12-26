# Find the Streamlit install commands

Walk through the Streamlit documentation in a real Chromium window.

**Requirements** · Linux X11 and Chromium. [Install Showflow](../GETTING_STARTED.md#installation) first.

![Walk through the Streamlit documentation in a real Chromium window.](../media/installation.gif)

[Agent prompt](#agent-prompt) · [Setup](#setup) · [Python instructions](#python-instructions) · [Check the result](#check-the-result)

## Agent prompt

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/live/installation.py on Linux X11 to record a real Chromium
window at https://docs.streamlit.io/. Open Setup and installation and scroll
to the command block. Show pip install streamlit and streamlit hello without
running them. Use examples/to_gif.py and verify both commands are readable
in the final frames. Return installation.mp4 and installation.gif.
```

## Setup

Use an existing Showflow checkout or clone the example scripts once.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Python instructions

**1. Prepare Chromium.** On Debian or Ubuntu, run `sudo apt install xvfb xauth libxtst6`. The [browser helper](https://github.com/dataprofessor/showflow/blob/master/examples/live/browser_window.py) launches Chromium in a private X11 display with a fresh profile. The page needs internet access.

**2. Record the live page.** Click **Setup and installation** and scroll to the command block. Run the [complete script](https://github.com/dataprofessor/showflow/blob/master/examples/live/installation.py) from the repository root.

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

## Check the result

Open `installation.mp4` and `installation.gif`. Check that both Streamlit commands are readable.

## Recording notes

Chromium fills a private 1280 × 800 display. The walkthrough shows where to find `pip install streamlit` and `streamlit hello` without running either command. The script hides the cookie banner for this session and leaves consent settings unchanged.

**Next** · [Explore the PyPI page](package.md) · [All tutorials](index.md)
