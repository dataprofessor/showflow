# Video quality

Use full screen on a high-resolution display to compare text detail. Watch pointer motion on a 60 Hz or faster display.

## Resolution

Both clips play at 60 fps. These compressed MP4s retain the original pixel dimensions. Small players downscale both, which can hide the difference.

<div class="sf-compare">
<div class="sf-clips">
<article><header>1920 × 1080 </header>
<video controls playsinline preload="none" aria-label="1920 × 1080" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch 1920 × 1080</a></video></article>
<article><header>3840 × 2160 <small>Default</small></header>
<video controls playsinline preload="none" aria-label="3840 × 2160" poster="../../media/visual/uhd.webp" src="../media/visual/uhd.mp4"><a href="../media/visual/uhd.mp4">Watch 3840 × 2160</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Frame rate

Both clips are 1080p. At 60 fps the recorder samples the cursor twice as often as at 30 fps. Choose 30 fps for faster drafts.

<div class="sf-compare">
<div class="sf-clips">
<article><header>30 fps </header>
<video controls playsinline preload="none" aria-label="30 fps" poster="../../media/visual/thirty.webp" src="../media/visual/thirty.mp4"><a href="../media/visual/thirty.mp4">Watch 30 fps</a></video></article>
<article><header>60 fps <small>Default</small></header>
<video controls playsinline preload="none" aria-label="60 fps" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch 60 fps</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>


## Recreate the comparison

[Install Showflow](../GETTING_STARTED.md) and run this in a fresh directory. The script saves editable projects and MP4s. The web previews use compressed copies.

```python
from showflow import Browser, Camera, Cursor, Recorder

def record(name, *, speed=.5, movement="natural", os="macos", theme="light",
           camera="off", resolution="1080p", fps=60, **options):
    options["hide"] = "#onetrust-consent-sdk, #onetrust-banner-sdk, .onetrust-pc-dark-filter"
    with Recorder(name, resolution=resolution, fps=fps,
                  browser=Browser(name="none", os=os, theme=theme, zoom=1.25),
                  camera=Camera(mode=camera),
                  cursor=Cursor(speed=speed, movement=movement),
                  cursor_size=1.5, **options) as rec:
        rec.open("https://docs.streamlit.io/", hold=.65,
                 caption="Explore the Streamlit docs")
        link = rec.page.locator('a[href="/get-started/installation"]:visible').last
        assert "Setup and installation" in link.inner_text()
        rec.click(link, hold=1.85, caption="Install `streamlit` with pip",
                  narration="Open the installation guide.")
        rec.page.get_by_role("heading", name="Install Streamlit", exact=True).wait_for()
    rec.export(name + ".mp4", quality="fast")

record("thirty", fps=30)
record("natural", fps=60)
record("uhd", resolution="4k", fps=60)
```

## Ask a coding agent

```text
Use Showflow to record https://docs.streamlit.io/ at 125% zoom without a browser frame.
Click Setup and installation and verify that Install Streamlit appears.
With camera off compare 1080p30, 1080p60 and 4K60. Verify dimensions and fps with ffprobe.
Use real pages, check the exported MP4s and keep the editable projects.
```

[Read the feature guide](../features/export.md) · [Compare more settings](index.md)
