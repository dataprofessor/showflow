# Captions

Find a position that leaves the click target and command visible. Captions are off by default.

## Default captions in action

[Watch the narrated VS Code and Streamlit walkthrough](../media/aurora-workflow.mp4) · [Subtitles](../media/aurora-workflow.srt)

The cursor opens the terminal, starts Streamlit and arranges the windows side by side. Watch the chart update after the color edit. The apps ran on Linux with macOS-style window controls and a simulated Mission Control overview.

## Position

Each row plays together. Captions default to the bottom left with 42% transparency (58% opacity). Each position uses the default 58% opacity. Use `auto` to let Showflow avoid a target near the bottom.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Top left </header>
<video controls playsinline preload="none" aria-label="Top left" poster="../../media/visual/top-left.webp" src="../media/visual/top-left.mp4"><a href="../media/visual/top-left.mp4">Watch Top left</a></video></article>
<article><header>Top center </header>
<video controls playsinline preload="none" aria-label="Top center" poster="../../media/visual/top-center.webp" src="../media/visual/top-center.mp4"><a href="../media/visual/top-center.mp4">Watch Top center</a></video></article>
<article><header>Top right </header>
<video controls playsinline preload="none" aria-label="Top right" poster="../../media/visual/top-right.webp" src="../media/visual/top-right.mp4"><a href="../media/visual/top-right.mp4">Watch Top right</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

<div class="sf-compare">
<div class="sf-clips">
<article><header>Bottom left <small>Default position</small></header>
<video controls playsinline preload="none" aria-label="Bottom left" poster="../../media/visual/bottom-left.webp" src="../media/visual/bottom-left.mp4"><a href="../media/visual/bottom-left.mp4">Watch Bottom left</a></video></article>
<article><header>Bottom center</header>
<video controls playsinline preload="none" aria-label="Bottom center" poster="../../media/visual/bottom-center.webp" src="../media/visual/bottom-center.mp4"><a href="../media/visual/bottom-center.mp4">Watch Bottom center</a></video></article>
<article><header>Bottom right </header>
<video controls playsinline preload="none" aria-label="Bottom right" poster="../../media/visual/bottom-right.webp" src="../media/visual/bottom-right.mp4"><a href="../media/visual/bottom-right.mp4">Watch Bottom right</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Container opacity

The default opacity is 58%. Higher opacity hides more of the page behind the text. The range is 0 to 1. Check the second caption over the code sample in full screen.

<div class="sf-compare">
<div class="sf-clips">
<article><header>30% </header>
<video controls playsinline preload="none" aria-label="30%" poster="../../media/visual/opacity30.webp" src="../media/visual/opacity30.mp4"><a href="../media/visual/opacity30.mp4">Watch 30%</a></video></article>
<article><header>58% <small>Default</small></header>
<video controls playsinline preload="none" aria-label="58%" poster="../../media/visual/bottom-left.webp" src="../media/visual/bottom-left.mp4"><a href="../media/visual/bottom-left.mp4">Watch 58%</a></video></article>
<article><header>70% </header>
<video controls playsinline preload="none" aria-label="70%" poster="../../media/visual/opacity70.webp" src="../media/visual/opacity70.mp4"><a href="../media/visual/opacity70.mp4">Watch 70%</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>


## Recreate the comparison

[Install Showflow](../GETTING_STARTED.md) and run this in a fresh directory. The script saves editable projects and MP4s. The web previews use compressed copies.

```python
from showflow import Browser, Camera, Caption, Cursor, Project, Recorder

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

record("natural")
project = Project.load("natural")
for edge in ("top", "bottom"):
    for align in ("left", "center", "right"):
        position = f"{edge}-{align}"
        style = Caption(enabled=True, position=position)
        project.export(position + ".mp4", captions=style, quality="fast")
for value in (0.3, 0.7):
    style = Caption(enabled=True, opacity=value)
    project.export(f"opacity{int(value * 100)}.mp4", captions=style, quality="fast")
```

## Ask a coding agent

```text
Use Showflow to record https://docs.streamlit.io/ at 125% zoom without a browser frame.
Click Setup and installation and verify that Install Streamlit appears.
Save a short caption for each scene. At 1080p60 with camera off, export the same project
with six fixed positions at 58% opacity. Also try 30% and 70% at the bottom left.
Use real pages, check the exported MP4s and keep the editable projects.
```

[Read the feature guide](../features/captions.md) · [Compare more settings](index.md)
