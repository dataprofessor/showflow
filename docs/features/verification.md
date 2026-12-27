# Verified recordings

[Install Showflow 0.1.10 or later](../GETTING_STARTED.md#install-showflow). For a separate check of the exported frames, see [visual review](review.md).

## Record and verify a tutorial

This recording opens the Python documentation, clicks **Tutorial**, checks the destination path and looks for the tutorial title in the viewport. The preview is a compressed copy of the 1080p recording.

<video controls playsinline preload="metadata" width="100%" aria-label="Watch the verified Python tutorial" src="../media/verified.mp4"><a href="../media/verified.mp4">Watch the recording</a></video>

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

In strict mode, choose an outcome that changes when you click. For example, use `rec.click("Save", expect="text=Saved successfully")` when the message appears only after saving. A path that was already current, an unchanged visible result, or text already visible as the only evidence for a click will stop the recording. For a persistent status element, Showflow allows up to 1.5 seconds for its visible text or supported control state to change. For slower updates, match the final state directly.

For a result that appears after a delay, pass a specific locator to the click. Showflow waits before taking the result frame. A later `expect_text()` checks the live viewport at that moment. Use `rec.show(...)` to capture content that arrived after the scene.

## Choose a preset

| Preset | What changes |
| --- | --- |
| `tutorial` (default) | Guided timing and bottom-left captions with 42% background transparency |
| `product` | Aurora background, 6% padding and cursor speed 0.65 |
| `developer` | Dark theme, guided timing and maximum zoom 1.2 |
| `social` | Brisk timing, automatic captions and cursor speed 0.85 |
| `minimal` | Fixed page view without automatic zoom |
| `dataprofessor` | Dark theme, blue caption badge and 6% padding |

These browser presets use page-only capture. Set `theme="dark"`, `background="mist"`, `captions=False` or pass a [camera or cursor](../api/settings.md) to customize them. Showflow calculates reading time from the action, content and caption. Explicit holds take precedence.

Automatic labels use the page title or target text. Supply `caption=` to choose the wording yourself. With [narration](narration.md) enabled, those labels can be spoken. Review them before using hosted speech services. Narration is off by default.

## What strict mode checks

- Browser capture requires HTTP or HTTPS, including real apps on localhost. It rejects unsupported URLs, common error pages, empty documents, direct `page.set_content()` calls and some intercepted responses. The CLI demo now needs access to the Python docs.
- Recorder clicks require a URL change, newly focused text field, explicit expectation or an immediate `expect_text()`. A URL change alone cannot establish business success. Check the intended path and visible result. For typing, supply `result=` for formatted fields.
- Direct Playwright capture checks the page at entry and exit. Navigate before entering the block and use your own assertions for actions inside it.
- Browser projects check frame hashes and sample for blank frames. Long static scenes are warnings because a reading pause can be intentional. `sf.record` also enables the browser QA report by default. Inspect the generated `.qa.html` for visual issues. QA warnings do not prevent export.
- Terminal commands execute in the real shell. Use `rec.run("python --version", expect_output="Python")` to require a substring in the command transcript. By default a nonzero exit raises. Use `check=False` for an intentional failure and inspect the return code. Direct X11 capture records the display and cannot interpret commands.
- The explicit `authenticity="fixture"` mode is for automated tests only. It skips source checks and marks the evidence as a fixture. Never distribute these clips as demos.

## Review evidence

`provenance=True` writes a neighboring `.provenance.json` with the output SHA-256 and available capture evidence. Use `--provenance` with `showflow record`. For editable projects the events describe original capture order, even after a timeline edit. Older projects without evidence can still be rendered, but cannot produce this sidecar.

Browser session events identify origins and observed checks. Terminal events can include exit codes. The sidecar omits typed values, command text and URL paths. A hostname, the footage, editable project and QA files can still contain sensitive information.

This evidence is local and unsigned. Showflow cannot determine whether a site serves staged content, whether a shell command prints a truthful claim, or whether an external script changes the page between checks. Review the source, outcomes and exported frames before sharing.

## Adaptive timing and diagnostics

**Since 0.1.12.** Use `pace="adaptive"` to check both loading indicators and changes in the visible page. This is separate from export pacing for narration.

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

## Rehearse and check a walkthrough

**Since 0.1.12.**

Use rehearsal for public, read-only documentation tours. The following example visits the official Python tutorial and scrolls to a division example.

```python
import showflow as sf

with sf.record(
    "division.mp4",
    browser=sf.Browser(name="none", zoom="auto"),
    camera=sf.Camera(mode="smart"),
    pace="adaptive",
    rehearsal=True,
    quality_check=True,
    diagnostics=True,
) as rec:
    rec.open("https://docs.python.org/3/", ready_selector="h1",
             caption="How does Python handle division?")
    rec.click("Tutorial", path="/3/tutorial/index.html",
              caption="Start with the tutorial.")
    chapter = "css=a[href='introduction.html']:has-text('Informal')"
    rec.scroll_to(chapter, caption="Find chapter 3.")
    rec.click(chapter, path="/3/tutorial/introduction.html",
              caption="Open the introduction.")
    rec.scroll_to("css=pre:has-text('8 / 5')", caption="Read the division example.")

print(rec.report())
```

### What happens during rehearsal

The context collects steps until the block ends. A separate browser checks the page, tests click readiness without clicking, and visits the approved destination URLs directly. Rehearsal may scroll and make GET or HEAD requests. Only supply URLs you know are safe to visit twice. The recording starts after the checks pass. A page can change between runs, so Showflow checks the link again immediately before dispatch.

- Use one `open` without a query string, followed by `show`, `scroll_to` or `click` with a same-origin link and explicit destination path. Targets are exact text or selector strings. Prefix CSS selectors with `css=`.
- For forms, buttons, signed-in sessions, query parameters or Playwright locators, omit `rehearsal=True` and use the live recorder. Avoid replaying actions with external effects.
- For checks alone, use `sf.preflight(plan, follow=True)` with a [browser plan](../agents/local.md). Use `dry_run=True` for a local prerequisite check without visiting the site.
- With adaptive pacing, Showflow counts visible words, code rows and operators, and estimates chart density from visible graphics. Scrolling first moves the cursor to the intended panel and checks the panel's actual offset. On enlarged pages, the smart camera adds at most enough magnification to reach 125% combined zoom. At 125% page zoom or higher it keeps the full viewport. Numeric camera settings still take precedence.

### Read the report

Call `rec.report()` after export or set `diagnostics=True` to write a `.diagnostics.json` file. Check the individual scene outcomes, zoom factors, reading times and visual flags. The rehearsal results list steps after the opening page. The captured scene list includes that opening page.

Browser QA is enabled by default in `sf.record`. Use `quality_check=True` to enable it explicitly in `sf.Recorder` or `False` to skip it. The analyzer checks decoded frames for blank imagery and timing gaps and uses the interaction track to flag possible clipping, camera changes and cursor jumps. Inspect the `.qa.html` contact sheet before sharing. A warning does not cancel export.

The privacy summary counts marked elements in the main document at scene boundaries. Zero detections cannot rule out sensitive content in images, embedded frames or transient UI. Keep the capture and QA thumbnails private until reviewed.

### Record a replacement scene

Open the exact page you need in a fresh browser. The callback runs once. Only its last captured scene goes into the new project. The original project and the other scenes stay intact.

```python
project = sf.Project.load("division.project")

def replacement(take):
    take.open("https://docs.python.org/3/tutorial/introduction.html")
    take.scroll_to("css=pre:has-text('17 // 3')",
                   caption="Compare floor division with the remainder.")

revised = project.rerecord_scene(
    5, replacement, output="revised",
    browser=sf.Browser(name="none", zoom="auto"),
    pace="adaptive",
)
revised.export("revised.mp4", qa=True)
```

Use a completed strict browser project and a one-based capture scene number. Match the original browser frame and pass any custom privacy selectors, theme or zoom again. In 0.1.17, the original narration is retained by default. To change it, supply new narration in the callback and pass `preserve_narration=False` to `rerecord_scene()`. Review the transition into and out of the replacement. Showflow does not replay earlier actions or restore application state automatically.
