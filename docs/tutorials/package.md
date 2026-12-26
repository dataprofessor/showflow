# Explore Showflow on PyPI

Show how to find the latest wheel and source archive on PyPI.

**Requirements** · Linux X11 and Chromium. [Install Showflow](../GETTING_STARTED.md#installation) first.

![Show how to find the latest wheel and source archive on PyPI.](../media/package.gif)

[Agent prompt](#agent-prompt) · [Setup](#setup) · [Python instructions](#python-instructions) · [Check the result](#check-the-result)

## Agent prompt

```text
Use the Showflow repository at https://github.com/dataprofessor/showflow.
Run examples/live/package.py on Linux X11 to record a real Chromium window
at https://pypi.org/project/showflow/. Point to the pip install command,
open Release history, then show Release files. Check that the source archive
and wheel are visible. Use examples/to_gif.py to make a looping GIF. Return
package.mp4 and package.gif.
```

## Setup

Use an existing Showflow checkout or clone the example scripts once.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Python instructions

**1. Prepare Chromium.** On Debian or Ubuntu, run `sudo apt install xvfb xauth libxtst6`. The [browser helper](https://github.com/dataprofessor/showflow/blob/master/examples/live/browser_window.py) launches Chromium in a private X11 display with a fresh profile. The page needs internet access.

**2. Record the live page.** Point to the pip command, check the release history, and open the files tab. The script dismisses optional PyPI notices in the temporary profile. Run the [complete script](https://github.com/dataprofessor/showflow/blob/master/examples/live/package.py) from the repository root.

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

## Check the result

Open `package.mp4` and `package.gif`. Check that both the wheel and source archive appear.

## Recording notes

Chromium fills a private 1280 × 800 display, so no desktop wallpaper appears. The script opens Showflow’s live PyPI page in a fresh profile. The version and filenames may change with each release.

**Next** · [Record your own browser walkthrough](../features/browser.md) · [All tutorials](index.md)
