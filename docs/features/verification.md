# Verified recordings

[Install Showflow 0.1.10 or later](../GETTING_STARTED.md#install-showflow). For a separate check of the exported frames, see [visual review](review.md).

## Record and verify a tutorial

This recording opens the Python documentation, clicks **Tutorial**, checks the destination path and looks for the tutorial title in the viewport. The preview is a compressed copy of the 1080p recording.

<video controls playsinline preload="metadata" width="100%" src="../media/verified.mp4"><a href="../media/verified.mp4">Watch the recording</a></video>

Run this in an empty folder. You need internet access to the live site.

```python
import showflow as sf

with sf.record("verified.mp4", preset="tutorial", resolution="1080p",
               fps=30, quality="fast", provenance=True) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", path="/3/tutorial/index.html")
    rec.expect_text("The Python Tutorial")

print(rec.validate())
```

The block saves the project and exports on successful completion. A failed assertion stops the recording. A partial project folder may remain for diagnosis. Choose a fresh destination before trying again.

For a result that appears after a delay, pass `expect="css=h1"` or a more specific locator to the click. Showflow waits before taking the result frame. A later `expect_text()` checks the live viewport at that moment. Use `rec.show(...)` to capture content that arrived after the scene.

## Choose a preset

| Preset | What changes |
| --- | --- |
| `tutorial` (default) | Guided timing and automatically placed captions |
| `product` | Aurora background, 6% padding and cursor speed 0.65 |
| `developer` | Dark theme, guided timing and maximum zoom 1.2 |
| `social` | Brisk timing, automatic captions and cursor speed 0.85 |
| `minimal` | Fixed page view without automatic zoom |
| `dataprofessor` | Dark theme, blue caption badge and 6% padding |

These browser presets use page-only capture. Set `theme="dark"`, `background="mist"`, `captions=False` or pass a [camera or cursor](../api/settings.md) to customize them. Showflow calculates reading time from the action, content and caption. Explicit holds take precedence.

Automatic labels use the page title or target text. Supply `caption=` to choose the wording yourself. With [narration](narration.md) enabled, those labels can be spoken. Review them before using hosted speech services. Narration is off by default.

## What strict mode checks

- Browser capture requires HTTP or HTTPS, including real apps on localhost. It rejects unsupported URLs, common error pages, empty documents, direct `page.set_content()` calls and some intercepted responses. The CLI demo now needs access to the Python docs.
- Recorder clicks require a URL change, focused text field, explicit expectation or an immediate `expect_text()`. A URL change alone cannot establish business success. Check the intended path and visible result. For typing, supply `result=` for formatted fields.
- Direct Playwright capture checks the page at entry and exit. Navigate before entering the block and use your own assertions for actions inside it.
- Browser projects check frame hashes and sample for blank frames. Long static scenes are warnings because a reading pause can be intentional. `sf.record` also enables the browser QA report by default. Inspect the generated `.qa.html` for visual issues. QA warnings do not prevent export.
- Terminal commands execute in the real shell. Use `rec.run("python --version", expect_output="Python")` to require a substring in the command transcript. By default a nonzero exit raises. Use `check=False` for an intentional failure and inspect the return code. Direct X11 capture records the display and cannot interpret commands.
- The explicit `authenticity="fixture"` mode is for automated tests only. It skips source checks and marks the evidence as a fixture. Never distribute these clips as demos.

## Review evidence

`provenance=True` writes a neighboring `.provenance.json` with the output SHA-256 and available capture evidence. Use `--provenance` with `showflow record`. For editable projects the events describe original capture order, even after a timeline edit. Older projects without evidence can still be rendered, but cannot produce this sidecar.

Browser session events identify origins and observed checks. Terminal events can include exit codes. The sidecar omits typed values, command text and URL paths. A hostname, the footage, editable project and QA files can still contain sensitive information.

This evidence is local and unsigned. Showflow cannot determine whether a site serves staged content, whether a shell command prints a truthful claim, or whether an external script changes the page between checks. Review the source, outcomes and exported frames before sharing.

## Adaptive timing and diagnostics

**Source only · 0.1.12 development.** Use `pace="adaptive"` to check both loading indicators and changes in the visible page. This is separate from export pacing for narration.

```python
import showflow as sf

with sf.record("walkthrough.mp4", pace="adaptive", diagnostics=True,
               isolated=True, resolution="1080p", fps=30) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", path="/3/tutorial/index.html")
    rec.wait_until_stable(timeout=4000, quiet=250)
    rec.expect_text("The Python Tutorial")

print(rec.verify())
```

Automatic settling makes a bounded attempt per action. Check `observation.stable` in `walkthrough.diagnostics.json` for timeouts. Explicit `wait_until_stable` fails the take on timeout. To ignore motion elsewhere, pass `region=(x, y, width, height)` in viewport CSS pixels. Loading indicators still apply to the page. Sampling can miss short or subtle changes, so always assert the intended result.

`verify()` summarizes capture order. **Verified** means an explicit check such as a path, field value, visible text or terminal transcript passed. **Captured** records a scene without a result assertion. **Inconclusive** includes clicks with only a URL change. A failed guard prevents export. Use [visual review](review.md) for the edited output.

Diagnostics include wall times, scene timings and observation counts. Verification time includes settling and frame capture. It overlaps observation time. The report omits page text, typed values and URLs. `isolated=True` limits the recorder to its own fresh browser page and disables service workers and downloads. Native desktop capture cannot guarantee per-app exclusions or notification hiding. Use a private display for desktop tutorials.

[Check plans, run benchmarks and connect coding agents](../agents/local.md)
