# Audio

Choose a voice during group playback or play each clip separately. The narration starts at the click.

## Local narration

Both Kokoro voices say “Open the installation guide.” Run `showflow download` once to [prepare local narration](../GETTING_STARTED.md#add-local-narration).

<div class="sf-compare">
<div class="sf-clips">
<article><header>Silent <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Silent" poster="../../media/visual/natural.webp" src="../media/visual/natural.mp4"><a href="../media/visual/natural.mp4">Watch Silent</a></video></article>
<article><header>af_heart </header>
<video controls playsinline preload="none" aria-label="af_heart" poster="../../media/visual/af_heart.webp" src="../media/visual/af_heart.mp4"><a href="../media/visual/af_heart.mp4">Watch af_heart</a></video></article>
<article><header>am_michael </header>
<video controls playsinline preload="none" aria-label="am_michael" poster="../../media/visual/am_michael.webp" src="../media/visual/am_michael.mp4"><a href="../media/visual/am_michael.mp4">Watch am_michael</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button><select aria-label="Listen to"><option value="0" >Listen to Silent</option><option value="1" selected>Listen to af_heart</option><option value="2" >Listen to am_michael</option></select></div>
<output></output>
</div>

## Keyboard sounds

Listen as Showflow types `pathlib` into the Python documentation search field. The volume range is 0 to 1. Use `type` for individual keystrokes. Instant `fill` is silent.

<div class="sf-compare">
<div class="sf-clips">
<article><header>Muted · 0 </header>
<video controls playsinline preload="none" aria-label="Muted · 0" poster="../../media/visual/quiet.webp" src="../media/visual/quiet.mp4"><a href="../media/visual/quiet.mp4">Watch Muted · 0</a></video></article>
<article><header>Keys · 0.65 <small>Default</small></header>
<video controls playsinline preload="none" aria-label="Keys · 0.65" poster="../../media/visual/keys.webp" src="../media/visual/keys.mp4"><a href="../media/visual/keys.mp4">Watch Keys · 0.65</a></video></article>
</div>
<div class="sf-playback" hidden><button type="button">Play together ↻</button><button type="button">Pause all</button><select aria-label="Listen to"><option value="0" >Listen to Muted · 0</option><option value="1" selected>Listen to Keys · 0.65</option></select></div>
<output></output>
</div>


## Recreate the comparison

[Install Showflow](../GETTING_STARTED.md) and run this in a fresh directory. The script saves editable projects and MP4s. The web previews use compressed copies.

```python
from showflow import Browser, Camera, Caption, Cursor, Narration, Project, Recorder

def record(name, *, speed=.5, movement="natural", os="macos", theme="light",
           camera="off", resolution="1080p", fps=60, task="tour", **options):
    if task == "tour":
        options["hide"] = "#onetrust-consent-sdk, #onetrust-banner-sdk, .onetrust-pc-dark-filter"
    with Recorder(name, resolution=resolution, fps=fps,
                  browser=Browser(name="none", os=os, theme=theme, zoom=1.25),
                  camera=Camera(mode=camera),
                  cursor=Cursor(speed=speed, movement=movement),
                  cursor_size=1.5, **options) as rec:
        if task == "type":
            rec.open("https://docs.python.org/3/", hold=.45)
            search = rec.page.locator('input[name=q]:visible').first
            rec.click(search, hold=.2)
            rec.type(search, "pathlib", delay_ms=125, hold=.95)
            assert search.input_value() == "pathlib"
        else:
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
for voice in ("af_heart", "am_michael"):
    project.export(voice + ".mp4", narration=Narration(voice=voice), quality="fast")

record("keys", task="type", camera="smart")
Project.load("keys").export("quiet.mp4", keyboard_volume=0, quality="fast")
```

## Ask a coding agent

```text
Use Showflow to record https://docs.streamlit.io/ at 125% zoom without a browser frame.
Click Setup and installation and verify that Install Streamlit appears.
Compare silent output with local Kokoro voices af_heart and am_michael saying
“Open the installation guide.” Then type pathlib into https://docs.python.org/3/
using the visible search field and compare keyboard volumes 0 and 0.65.
Use real pages, check the exported MP4s and keep the editable projects.
```

[Read the feature guide](../features/narration.md) · [Compare more settings](index.md)
