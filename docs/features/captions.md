# Captions

Captions are off by default. Use `Caption(enabled=True)` in Python or `--captions` on the CLI. Compact and lower-third captions start at the bottom left with 42% background transparency (58% opacity). Re-exporting keeps the saved position and transparency unless you override them.

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

## Caption every narrated action

In 0.1.17, use the same text for speech and on-screen captions. Write one short narration line per action, then export the saved project.

```python
from showflow import Project

project = Project.load("tutorial.project")
project.export("captioned.mp4", narration=True, captions="narration",
               subtitles=("srt", "vtt"), qa=True)
```

This mode replaces the displayed caption with the corresponding narration text for each scene during export. It keeps the stored timeline intact. Silent scenes, reused shots and WAV files need an authored caption. Export stops at the first missing line so you can fill the gap. Captions stay visible for the scene. Use `captions=True` to keep separately written captions.

## Instructional lower thirds

Use `style="lower-third"` for a bold heading and a shorter explanation. The default `compact` style keeps the original single line and numbered badge. Captions are optional in both styles.

![A lower third spans VS Code and the running Streamlit app while the chart refreshes](../media/lower-third.webp)

Set the style once. Each action accepts a string, a heading, a description or both. A plain string uses the description style. Backticks mark inline code in either field.

```python
from showflow import Caption, Recorder

lesson = Caption(enabled=True, style="lower-third", position="auto", rise=True)
with Recorder("python-tour", captions=lesson, pace="guided") as rec:
    rec.open("https://docs.python.org/3/", ready_selector="h1",
             caption={"heading": "Explore Python",
                      "text": "Start on the Python documentation home page."})
    rec.click("Tutorial", path="/3/tutorial/index.html",
              caption={"heading": "Open the tutorial",
                       "text": "Use the table of contents to find a chapter."})

rec.export("python-tour.mp4")
```

### Restyle a saved project

Showflow stores both fields in `timeline.json`. Use the project's `editor.html` to edit a caption or add a heading. Export again with the downloaded timeline using `--timeline edited.json`. A compact export joins the two fields with a dash. Shorten long text to fit one line before exporting in compact mode.

```python
from showflow import Caption, Project

project = Project.load("python-tour.project")
project.export("compact.mp4", captions=Caption(enabled=True))
project.export("wide.mp4", captions=Caption(
    enabled=True, style="lower-third", width="68%", progress="bar",
    background="#091D24", accent="#92F5DD", opacity=.83,
))
```

### CLI and JSON plans

Run the [Python documentation plan](https://github.com/dataprofessor/showflow/blob/master/examples/plans/lower-thirds.json) from the repository root. The second command works offline.

```sh
showflow record examples/plans/lower-thirds.json tour.mp4 --project
showflow export tour.project alternate.mp4 --captions --caption-style lower-third \
  --caption-design '{"width":"60%","progress":"bar"}' --caption-opacity 83%
```

Set `"captions": true` and `"caption_style": "lower-third"` at the top of a recording plan. Put layout and color options in `caption_design`. Each step takes its own `caption` object. Keep existing top-level settings such as `caption_font`, `caption_align`, `caption_transparency`, `caption_blur` and `caption_fade`. For example, opacity of 83% means `"caption_transparency": 0.17`.

### Lower-third controls

| Python setting | Effect |
| --- | --- |
| `position="bottom-left"` | Moves the panel. Use `auto` to account for recorded interaction targets. |
| `text_align="left"` | Aligns lines left, center or right within the panel. |
| `width="auto"` | Measures all enabled captions together. Also accepts a fraction such as `0.65`, a percentage or a pixel width at 1080p. Wide cards are capped at 1824 pixels. |
| `padding=28`, `radius=20` | Internal spacing and corner radius in 1080p pixels. Both scale with the video. |
| `background="#091D24"`, `opacity=.58` | Sets the charcoal-teal surface and its opacity. |
| `font="Inter"`, `heading_color=None`, `text_color=None` | Automatic ink colors respond to estimated contrast. Set either color to a hex value to override it. |
| `accent="#92F5DD"`, `show_step=True` | Colors the counter and progress. Hide the number independently. |
| `progress="segments"` | Choose `segments`, `bar` or `none`. Very long sequences use a bar when segments would be too narrow. Hide both elements to remove the divider. |
| `blur=8`, `shadow=.32` | Backdrop blur in design pixels and shadow intensity from 0 to 1. Zero disables each effect. Presets may change blur. |
| `rise=False` | Set to `True` for a gentle upward entrance. The panel stays in place as adjacent captions change. Set `caption_fade=0` on export to disable transitions. |

Long descriptions wrap. The tallest caption sets the panel height across the sequence. Split unusually long explanations into steps. A narrow margin above or below a framed window can cause the panel to extend over the window. Review the result when changing placement.

### Caption a desktop MP4

Run `python examples/lower_thirds.py` from a checkout to produce both styles from [the same VS Code and Streamlit recording](../media/streamlit.mp4). The [complete example](https://github.com/dataprofessor/showflow/blob/master/examples/lower_thirds.py) uses `Caption.apply` with start times in seconds. Each caption lasts until the next start or the end of the video.

```python
from showflow import Caption

Caption(enabled=True, style="lower-third").apply(
    "docs/media/streamlit.mp4", "chart.mp4",
    [
        {"start": 0, "caption": {"heading": "Change the bar color"}},
        {"start": 5.8, "caption": "Watch Streamlit refresh the chart."},
    ],
)
```

Flat MP4s have no interaction targets, so automatic placement uses bottom center. Use a clean source without existing captions. The default output is 1080p at 30 fps. Choose `resolution="720p"` or `"4k"` and `fps=30` or `60`. The image fits a 16∶9 canvas with padding as needed. Existing audio streams are copied. Choose a new output filename.

## Themes and previews

Choose a caption theme once. Explicit settings such as `accent`, `progress` and `width` override its defaults. The classic theme uses the original numbered badge. The other five use lower thirds.

![Six caption treatments on the same recorded frame of VS Code and Streamlit](../media/caption-themes.webp)

Use [the theme comparison script](https://github.com/dataprofessor/showflow/blob/master/examples/caption_themes.py) or preview one frame of your own MP4. Both methods sample a real frame and save a PNG. Set a fixed position to preview a specific placement. A flat MP4 has no recorded target geometry.

```python
from showflow import Caption

style = Caption(enabled=True, theme="dataprofessor", accent="#92F5DD")
style.preview("demo.mp4", at=2, heading="Read the chart", text="Compare the bars.",
              step=1, total=3, output="frame.png")
style.compare("demo.mp4", at=2, heading="Read the chart", text="Compare the bars.",
              themes=["classic", "dataprofessor", "minimal", "light", "cinematic", "developer"],
              output="themes.png")
```

Use `--caption-theme developer` with `--captions` in record or export, or set `"caption_theme": "developer"` in a recording plan. The theme sets appearance. The `captions` switch controls visibility.

## Timing and subtitles

For editable projects, export directly from the project to preserve the actual scene boundaries. The default `sync="scene"` starts narration at the script offset. Use `sync="action"` to wait until the recorded event or the specified offset, whichever is later. This mode extends the final frame so the caption and narration can finish. It never repeats a click or changes the captured cursor path. Without an event, the script offset applies. For reading time alone, choose `pacing="reading"`.

```python
from showflow import Project, Caption

Project.load("lesson.project").export(
    "class.mp4", captions=Caption(enabled=True, theme="light", position="auto"),
    sync="action", subtitles=["srt", "vtt"], qa=True,
)
```

Set `narration=True` if the project has a narration script and the local voice is installed. SRT and WebVTT tracks use the **caption text** on the final scene clock, including scene edits, intro and switch offsets. They do not transcribe speech. You can export them with the on-screen captions disabled. Choose unused filenames.

```sh
showflow export lesson.project class.mp4 --captions --caption-theme light --sync action --subtitles srt vtt --qa
```

### Time an existing video

For a clean MP4, use the matching Showflow export report with one entry per caption. Alternatively, pass `evidence={"starts": [0, 5.8]}` using seconds from reviewed interaction or narration timestamps. With no evidence, Showflow samples visual changes at five frames per second. When the cut count is ambiguous, it allocates time by reading length. These estimates cannot establish which action a sentence describes. Review the warning and the generated `.timing.json` file before sharing. Use explicit starts in manual mode to correct an estimate.

```python
style.apply("clean.mp4", "guided.mp4", [
    {"heading": "Open the editor", "text": "Find the chart definition."},
    {"heading": "Review the result", "text": "Check the updated bars."},
], timing="auto", evidence="clean.export.json", subtitles=["vtt"])
```

### Reuse settings across a series

Run `python examples/lesson.py` in a checkout. Pass `config="showflow.toml"` to `showflow.record` to load an explicit TOML file. Python arguments override the corresponding configuration objects. Files are never loaded automatically. The file accepts local Kokoro settings only. Keep hosted credentials outside shared projects.

```toml
[video]
resolution = "1080p"
fps = 30

[captions]
enabled = true
theme = "dataprofessor"
position = "auto"
rise = true

[cursor]
speed = 0.5

[narration]
enabled = false
provider = "kokoro"
voice = "af_heart"
```

Automatic placement considers captured targets, focused fields, selections, tooltips, chart bounds and pointer positions when available. It favors the previous edge to reduce movement. Set a fixed position or use `avoid_obstruction=False` to keep auto placement at bottom center. Check the QA report for short reading times, crowded text, potential overlap, contrast and narration overruns. Missing metadata and unusual layouts can limit detection.

## Caption container opacity

Use `project.export("lesson.mp4", captions=True, caption_opacity=0.70)` to change just the container opacity while preserving the saved font, position, text and badge styling. For new recordings use `Caption(enabled=True, opacity="70%")`. Zero is transparent and one is opaque. Opacity takes precedence over transparency. The default compact caption container opacity is 58%. Scene-specific transparency overrides still apply. Blur scales with the square of container opacity and disappears at zero. The recorder selects light or dark text using the estimated brightness after blending. Pass `caption_blur=0` to keep the underlying content sharp at every opacity.

### Caption placement and review

`--caption-align auto` prefers bottom center, uses top center when the target would be obscured and keeps the previous position on a tie. The caption fades between positions at scene boundaries. Set a fixed alignment to override it. The Data Professor preset uses bottom-left placement and enables `--qa`. Use `--no-qa` to skip the review.

The offline review produces a self-contained .qa.html file with timestamped screenshots and a .qa.json file with scene details. It inspects frame counts, camera movement, cursor jumps, panel and cursor mismatches, potential target clipping, layout shifts, caption overlap and contrast, loading indicators and nearly blank frames. These are heuristics. QA examines a reduced-resolution luminance grid for each decoded frame, including switches, and checks presentation timestamps. The JSON report lists `frames_checked` and timestamped `alerts`. Detailed checks for caption contrast and scene content run twice per second. Brief problems and text outside measured targets may be missed. A sparse or blank design can trigger a warning. Some checks require the new capture metadata or a separate cursor track. The export timing excludes QA time. Recording totals include it.

### Caption styling

Select a font for the caption and scene counter with `--caption-font inter` in `showflow record`, `showflow demo` or `showflow export`. In a recording plan, set `"caption_font": "inter"` at the top level. Enable captions separately with `--captions`.

| Value | Typeface |
| --- | --- |
| dejavu | DejaVu Sans (default) |
| inter | Inter (bundled Latin subset) |
| ubuntu | Ubuntu Sans |
| serif | DejaVu Serif |
| mono | DejaVu Sans Mono |
| bold | DejaVu Sans Bold |

```sh
showflow record examples/plans/streamlit-zoom.json --captions --caption-font ubuntu --project
showflow export renders/streamlit-zoom/streamlit-zoom.project alternate.mp4 --captions --caption-font serif
```

The timeline editor includes a Caption font dropdown for each scene. Download its edited timeline and pass it to `showflow export` with `--timeline edited.json --captions`. A scene choice overrides the saved project default. An explicit export flag overrides all scenes. Older projects can use the editor.html from this release. Text in backticks keeps its neutral DejaVu Sans Mono Bold styling. Wider fonts may require shorter captions.

Use `--caption-transparency 35%` or `--caption-transparency 0.35` in `showflow record`, `showflow demo` and `showflow export`. In a JSON plan, set `"caption_transparency": 0.35`. Zero makes the background solid, 1 makes it invisible. The default background transparency is 42%, including the Data Professor preset, which uses a lighter 2.5 pixel blur. Set `--caption-text-transparency 12%` to let the backdrop show through the letters and inline code. This independent setting defaults to 12%. Use 0 for solid text. The JSON field is `caption_text_transparency`. It also works with `showflow agent`, `showflow tutorial` record and offline exports. The step counter uses white numbers on an opaque badge in both themes. Red (`#C82634`) is the default.

Use `--badge-color dataprofessor-blue` for `#3A8EEE`, sampled from [Data Professor’s channel artwork](https://github.com/dataprofessor/dataprofessor/blob/master/Twitter-Channel-Art.jpg). For custom colors use a quoted hex value such as `--badge-color '#174EA6'`. The JSON plan key is `"badge_color": "dataprofessor-blue"`. Saved projects keep the color unless you override it in `showflow export`. Choose a shade that contrasts with white numerals. The setting does not turn captions on by itself.
