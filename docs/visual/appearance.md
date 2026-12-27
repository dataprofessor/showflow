# Appearance

Compare light and dark themes, pointer styles and the space around the page.

[Compare Spectrum backgrounds](spectrum.md) with light or dark application windows.

## Theme

The real site responds to the browser color scheme. Other sites may ignore it. Use `system` to follow the browser environment.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Light <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Light" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch Light</a></video></article>
<article><header>Dark </header>
<video controls playsinline preload="none" aria-label="Dark" poster="../../media/visual/dark.webp" src="../media/visual/dark.mp4"><a href="../media/visual/dark.mp4">Watch Dark</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Pointer style

Use full screen to see the cursor outline. Both clips use Chromium on Linux. With the frame hidden, `Browser.os` selects the pointer style through the default automatic cursor setting.

<div class="sf-compare">
<div class="sf-clips">
<article><header>macOS <small>Default</small></header>
<video controls playsinline preload="none" aria-label="macOS" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch macOS</a></video></article>
<article><header>Ubuntu </header>
<video controls playsinline preload="none" aria-label="Ubuntu" poster="../../media/visual/ubuntu.webp" src="../media/visual/ubuntu.mp4"><a href="../media/visual/ubuntu.mp4">Watch Ubuntu</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Background

Padding accepts 0–30% of the canvas height. Try 8% to leave room for a shadow. The wallpaper example uses Xfce Blue. Supply a local image you can use if that file is unavailable.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Full bleed <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Full bleed" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch Full bleed</a></video></article>
<article><header>Aurora · 8% </header>
<video controls playsinline preload="none" aria-label="Aurora · 8%" poster="../../media/visual/gradient.webp" src="../media/visual/gradient.mp4"><a href="../media/visual/gradient.mp4">Watch Aurora · 8%</a></video></article>
<article><header>Wallpaper · 8% </header>
<video controls playsinline preload="none" aria-label="Wallpaper · 8%" poster="../../media/visual/wallpaper.webp" src="../media/visual/wallpaper.mp4"><a href="../media/visual/wallpaper.mp4">Watch Wallpaper · 8%</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Browser frames

These page captures use `Browser(name="none")`. For a decorative toolbar, change the browser argument in the script to one of these presets. Chrome is the default. Both use Chromium underneath. To show actual browser controls, use [desktop capture](../features/desktop.md).

```python
Browser(name="chrome", os="macos", zoom=1.25)
Browser(name="safari", os="macos", zoom=1.25)
```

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

record("natural")
record("dark", theme="dark")
record("ubuntu", os="ubuntu")
record("gradient", browser_padding="8%", background="aurora")
record("wallpaper", browser_padding="8%",
       background_image="/usr/share/backgrounds/xfce/xfce-blue.jpg")
```

## Ask a coding agent

```text
Use Showflow to record https://docs.streamlit.io/ at 125% zoom without a browser frame.
Click Setup and installation and verify that Install Streamlit appears.
At 1080p60 with camera off, compare light and dark, macOS and Ubuntu pointers,
and zero padding versus 8% with Aurora and a local wallpaper.
Use real pages, check the exported MP4s and keep the editable projects.
```

[Read the feature guide](../features/appearance.md) · [Compare more settings](index.md)
