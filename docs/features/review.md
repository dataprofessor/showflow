# Visual review

[Install Showflow 0.1.11 or later](../GETTING_STARTED.md#install-showflow) and optionally install Tesseract with English language data on the recording computer. Check `tesseract --version` before using text recognition.

`rec.validate()` reports what the recorder observed during capture. **`rec.review()` checks the exported MP4.** This matters when a page finishes loading after the recorded scene ends.

[Open a sample review](../media/python-review.html) · [See the original tutorial](verification.md)

## Review and repair a recording

In the 0.1.17 preview, export an editable project to a **new filename**. This example uses the project from the [recording below](#review-after-export).

```python
from showflow import Project

project = Project.load("verified.project")
stats = project.export("checked.mp4", qa=True, auto_correct=True, max_retries=2)
print(stats["corrections"]["remaining"])
```

The same options work with `rec.export()`. Automatic correction is off by default. Enabling it turns on QA. Use `qa="privacy"` to include the additional credential scan. Keep the project and QA files private until reviewed.

1. Showflow exports the captured frames and checks the resulting MP4.
2. It can move an overlapping caption, improve contrast, widen the view or extend a short reading pause. It respects explicit holds and avoids extending live scenes for reading. It never clicks, types or calls a speech provider again during a retry.
3. Each candidate must remove at least one scene issue and introduce none. If a group of changes fails, a later pass can try a smaller set. The limit is 0–3 retries after the original render. Zero runs the checks alone.
4. Open `checked.qa.html` and inspect the timestamps. The selected movie and sidecars use the requested name. `checked.corrections.json` records the attempts, cache hits, edits and remaining flags. The original timeline stays intact.

For a missing result or wrong action, [record a replacement scene](verification.md#record-a-replacement-scene). Check the surrounding scenes for continuity. Automatic correction cannot restore a missing action, prove success, or redact credentials.

### From the command line

Run these independently with your own plan, movie or project. For preflight, use a [read-only browser plan](../agents/local.md#check-a-walkthrough-before-recording) or tutorial outline. Full recording plans with presentation fields such as `hide` are outside the preflight format.

```sh
showflow doctor
showflow preflight tutorial.json
showflow review tutorial.mp4 --output review.json --fail-on-issues
showflow repair tutorial.project --draft --max-retries 2
showflow export tutorial.project final.mp4 --qa --auto-correct
```

`review` decodes the video and checks for blank frames, abrupt changes and uneven frame timing. A matching SHA-256 fingerprint lets it include scene findings from the adjacent QA JSON. A missing or stale report leaves only video checks. A fingerprint checks correspondence, not who made the report. Inspect intentional cuts and variable frame rates manually. With `--fail-on-issues`, a finding returns exit code 1.

`repair` writes `tutorial.repaired.mp4` by default. Use `-o another.mp4` to select a fresh path. It reads the saved project with default export settings and no narration. Add `--narration` for saved lines with local Kokoro, or use Python to supply your original export settings. The older `repair tutorial.mp4` command still requires the matching project and QA report and tries one revision.

## Window consistency

In the 0.1.17 preview, use `Recorder(..., quality_check=True)` or `rec.export("demo.mp4", qa=True)` for managed windows. The existing `qa="privacy"` mode includes the same checks. Open `demo.qa.html` for thumbnails or inspect `demo.qa.json` for timestamps. The issues also appear in `rec.review(ocr=False).issues`.

- The recorder measures VS Code's font size and title bar height per window and checks for conflicting icons or controls in macOS mode. It checks horizontal page overflow during settled paired edits. Older projects may lack these measurements.
- On eligible macOS-style editor and browser frames, QA looks for the ordered red, yellow and green controls near the upper left. Two or more misses across at least half of a scene's samples trigger a warning. Inspect `alerts[].time` and each scene's `control_samples` for details.
- A count of zero means no eligible samples. QA skips zoomed views, top caption overlays, fades and moving browser windows during a layout change. It does not grade raw display recordings. A cropped chart inside a fixed container can escape the page overflow check.

Check flagged frames alongside the actual application. Dimmed controls, compression or occlusion can affect detection. Compare the editor before and after resizing and inspect Mission Control manually. A clean report cannot prove authenticity.

## Review after export

Run this in an empty directory. The Python documentation must be online.

```python
import showflow as sf

with sf.record("verified.mp4", resolution="1080p", fps=30,
               quality="fast", provenance=True) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", path="/3/tutorial/index.html")
    rec.expect_text("The Python Tutorial")

report = rec.review()
print(report.issues)
print(report.recommendations)
report.save("review.html")
report.save("review.json")
```

The self-contained HTML contact sheet includes screenshots and timestamps. The JSON report omits images, expected strings and recognized text. It includes the capture evidence, which may contain site hostnames. Keep reports private until you have inspected them. Saving requires a new filename.

## Interpret the results

The reviewer samples one frame near the end of each exported scene. It includes existing QA warnings about timing, framing and captions when QA ran at export. The default `sf.record` settings enable QA. For a standalone terminal or desktop export through `Recorder`, review treats the movie as one scene.

- **Text match** means Tesseract found the expected words in the sample. This cannot prove that a transaction succeeded.
- **Expected text not confirmed** means the text may be missing, obscured, too small or misread. Check the screenshot and playback.
- **Text also present in caption** means an overlay could explain the match. Verify the underlying application.
- **Text check unavailable** means recognition was disabled, unavailable or failed. Text recognition runs locally. Set `ocr=False` to skip it.
- **No text assertion** means there was no phrase to check.

## Use with an agent

Pass extra checks by output scene number, starting at one. For example, `rec.review(expected={2: "The Python Tutorial"})` checks the second scene. Expectations from `rec.expect_text()` stay in the current recorder's memory and follow their original scenes when you reorder the timeline. Call `rec.export()` again after editing and review the new export.

```text
Review the latest Showflow MP4 with rec.review(). Save the JSON and HTML
locally. Inspect each flagged timestamp and compare the frame with the
intended outcome. Report missing or inconclusive checks. Fix presentation
issues by re-exporting the project. Never replay an external action or
substitute invented content to make a check pass.
```
