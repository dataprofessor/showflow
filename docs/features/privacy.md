# Privacy and redaction

[Install Showflow 0.1.11 or later](../GETTING_STARTED.md#install-showflow). Use a demo account with limited access. Keep originals and review files private.

## Protect browser recordings

Showflow masks password fields, credential labels and recognizable secrets such as bearer tokens, API keys and credentialed URLs before saving browser frames. This runs automatically with `Recorder`, `record`, `record_page` and `async_record_page`. Add CSS selectors for sensitive areas you know about, especially before typing into an unlabeled field.

```python
import showflow as sf

privacy = sf.Privacy(selectors=("#account-email", ".billing-address"))
with sf.record("account.mp4", privacy=privacy) as rec:
    rec.open(account_url)  # Set this to your account page URL.
```

Use `sf.Privacy(mode="blur", selectors=(".avatar",))` for softer edges. This also applies blur to automatically detected regions. **Keep the default solid mask for credentials.** Blurred text may still be readable.

The browser filter relies on page markup. It can miss canvas content, shadow DOM, partial tokens, text split across elements or very brief changes. It can also hide unrelated text. Check titles, URLs, action logs, captions and narration separately. Showflow rejects recognizable credentials in narration text before synthesis.

## Redact a terminal, desktop or existing video

Run this extra step for native desktop and terminal recordings. It creates a separate MP4. The source recording and project still contain their original pixels.

Install FFmpeg with ffprobe and Tesseract with English language data. On macOS use `brew install ffmpeg tesseract`. On Ubuntu use `sudo apt install ffmpeg tesseract-ocr tesseract-ocr-eng`.

```bash
showflow redact original.mp4 masked.mp4
showflow redact original.mp4 blurred.mp4 --mode blur --interval 0.25
```

Local OCR samples every 0.5 seconds by default. It covers matching lines throughout the clip, including earlier frames where a credential was partially typed. Moving text may leave gaps or cause extra masking. Check the whole clip before sharing. If no regions are found, the command stops without creating an output.

Add a rectangle with `--region 120 80 520 64`. Repeat for more areas. Coordinates are pixels from the top left in the order x, y, width, height. Use `--no-auto` with fixed regions to skip OCR and its Tesseract dependency.

```python
from showflow import redact_video

report = redact_video("original.mp4", "review.mp4", regions=[(120, 80, 520, 64)])
print(report["regions"])
```

Audio is removed by default. Use `--keep-audio` or `keep_audio=True` only after listening for spoken secrets. The report contains coordinates and settings. OCR stays local. If you accidentally shared a credential, revoke or rotate it.

## Incremental OCR

**Source only · 0.1.12 development.** Identical consecutive samples reuse earlier detections. Add `--incremental` or `incremental=True` to scan a full-width band around changed lines. Large changes and every eighth changed sample trigger a full scan. The report counts OCR scans and pixels. Cropping can change recognition accuracy. Keep full scans for sensitive material and review the entire result.
