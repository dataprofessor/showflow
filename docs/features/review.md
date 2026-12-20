# Visual review

**Source only · 0.1.11 development.** [Install from source](../GETTING_STARTED.md#install-showflow) and optionally install Tesseract with English language data on the recording computer. Check `tesseract --version` before using text recognition.

`rec.validate()` reports what the recorder observed during capture. **`rec.review()` checks the exported MP4.** This matters when a page finishes loading after the recorded scene ends.

[Open a sample review](../media/python-review.html) · [See the original tutorial](verification.md)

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
