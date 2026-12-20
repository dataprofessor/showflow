# Captions

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

## Caption container opacity

Use `project.export("lesson.mp4", captions=True, caption_opacity=0.70)` to change just the container opacity while preserving the saved font, position, text and badge styling. For new recordings use `Caption(enabled=True, opacity="70%")`. Zero is transparent and one is opaque. Opacity takes precedence over transparency. The default caption container opacity is 50%. Scene-specific transparency overrides still apply. Blur scales with the square of container opacity and disappears at zero. The recorder selects light or dark text using the estimated brightness after blending. Pass `caption_blur=0` to keep the underlying content sharp at every opacity.

### Caption placement and review

`--caption-align auto` prefers bottom center, uses top center when the target would be obscured and keeps the previous position on a tie. The caption fades between positions at scene boundaries. Set a fixed alignment to override it. The Data Professor preset enables automatic placement and `--qa`. Use `--no-qa` to skip the review.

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

Use `--caption-transparency 35%` or `--caption-transparency 0.35` in `showflow record`, `showflow demo` and `showflow export`. In a JSON plan, set `"caption_transparency": 0.35`. Zero makes the background solid, 1 makes it invisible. The default background transparency is 50%, including the Data Professor preset, which uses a lighter 2.5 pixel blur. Set `--caption-text-transparency 12%` to let the backdrop show through the letters and inline code. This independent setting defaults to 12%. Use 0 for solid text. The JSON field is `caption_text_transparency`. It also works with `showflow agent`, `showflow tutorial` record and offline exports. The step counter uses white numbers on an opaque badge in both themes. Red (`#C82634`) is the default.

Use `--badge-color dataprofessor-blue` for `#3A8EEE`, sampled from [Data Professor’s channel artwork](https://github.com/dataprofessor/dataprofessor/blob/master/Twitter-Channel-Art.jpg). For custom colors use a quoted hex value such as `--badge-color '#174EA6'`. The JSON plan key is `"badge_color": "dataprofessor-blue"`. Saved projects keep the color unless you override it in `showflow export`. Choose a shade that contrasts with white numerals. The setting does not turn captions on by itself.
