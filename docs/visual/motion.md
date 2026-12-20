# Cursor and camera

Watch the pointer travel to the orange installation card. Try a slower speed if viewers need time to find the target.

## Speed

`Cursor(speed=...)` accepts 0.05 through 5. Lower values lengthen travel. Start the clips together to see the difference in arrival times.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Slow · 0.25 </header>
<video controls playsinline preload="none" aria-label="Slow · 0.25" poster="../../media/visual/slow.webp" src="../media/visual/slow.mp4"><a href="../media/visual/slow.mp4">Watch Slow · 0.25</a></video></article>
<article><header>Natural · 0.5 <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Natural · 0.5" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch Natural · 0.5</a></video></article>
<article><header>Fast · 1 </header>
<video controls playsinline preload="none" aria-label="Fast · 1" poster="../../media/visual/fast.webp" src="../media/visual/fast.mp4"><a href="../media/visual/fast.mp4">Watch Fast · 1</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Path

At the same speed, compare the approach to the link. Direct motion removes the curve and final corrections.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Natural <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Natural" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch Natural</a></video></article>
<article><header>Direct </header>
<video controls playsinline preload="none" aria-label="Direct" poster="../../media/visual/direct.webp" src="../media/visual/direct.mp4"><a href="../media/visual/direct.mp4">Watch Direct</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button></div>
<output></output>
</div>

## Camera

Watch the page edges as the camera follows the click. Keep the camera off when the surrounding navigation matters.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Off </header>
<video controls playsinline preload="none" aria-label="Off" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch Off</a></video></article>
<article><header>Smart <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Smart" poster="../../media/visual/smart.webp" src="../media/visual/smart.mp4"><a href="../media/visual/smart.mp4">Watch Smart</a></video></article>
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

record("slow", speed=0.25)
record("natural", speed=0.5)
record("fast", speed=1)
record("direct", movement="direct")
record("smart", camera="smart")
```

## Ask a coding agent

```text
Use Showflow to record https://docs.streamlit.io/ at 125% zoom without a browser frame.
Click Setup and installation and verify that Install Streamlit appears.
At 1080p60 compare natural speeds 0.25, 0.5 and 1 with the camera off.
At 0.5 also try direct motion, then natural motion with smart camera.
Use real pages, check the exported MP4s and keep the editable projects.
```

[Read the feature guide](../features/cursor.md) · [Compare more settings](index.md)
