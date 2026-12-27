"""Local review of the encoded movie. Keep OCR text and expectations in memory."""
if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
import json
import re
import os
import shutil
import subprocess
from base64 import b64encode
from dataclasses import dataclass, field
from html import escape
from io import BytesIO
from pathlib import Path

from PIL import Image

from .credentials import child_env


def _run(*cmd, data=None):
    return subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=45, check=True, env={**child_env(), "OMP_THREAD_LIMIT": "1"}).stdout


def _sample(movie, at):
    return _run("ffmpeg", "-v", "error", "-ss", f"{at:.6f}", "-i", str(movie),
                "-frames:v", "1", "-vf", "scale=min(1920\\,iw):-2", "-f", "image2pipe",
                "-vcodec", "png", "-")


def _words(text):
    return re.findall(r"\w+", text.casefold())


def _check(raw, phrases, engine):
    if not phrases:
        return "No text assertion"
    if not engine:
        return "Text check unavailable"
    try:
        text = _run(engine, "stdin", "stdout", "--psm", "11", data=raw).decode("utf-8")
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return "Text check unavailable"
    # Match whole word sequences. Never include OCR output in a diagnostic.
    observed = " " + " ".join(_words(text)) + " "
    if all(_words(p) and " " + " ".join(_words(p)) + " " in observed for p in phrases):
        return "Text match"
    return "Expected text not confirmed"


def _advice(issue):
    if "window controls" in issue or "VS Code" in issue:
        return "Check the selected desktop appearance and compare the title bar before and after resizing."
    if issue.startswith("Text also"):
        return "Confirm the text is in the application itself or check an export without captions."
    if issue.startswith("Text check"):
        return "Install Tesseract with English language data or inspect the frame manually."
    if issue.startswith("Expected text"):
        return "Check the result frame. Wait for the expected element before ending the scene."
    if "caption" in issue.lower():
        return "Move the caption or adjust its opacity, then re-export the project."
    if "pointer" in issue.lower() or "target" in issue.lower() or "camera" in issue.lower():
        return "Review the target and camera framing at this timestamp."
    if "blank" in issue.lower() or "black" in issue.lower():
        return "Wait for the application to render before capturing this scene."
    if "static" in issue.lower():
        return "Check whether the reading pause is intentional."
    return "Inspect the affected scene before sharing."


@dataclass
class ReviewReport:
    scenes: list
    issues: list
    recommendations: list
    evidence: dict
    _images: list = field(repr=False)

    def save(self, path):
        """Write a self-contained HTML contact sheet or text-only JSON."""
        target = Path(path)
        if target.suffix.lower() == ".json":
            body = json.dumps(dict(scenes=self.scenes, issues=self.issues,
                                   recommendations=self.recommendations,
                                   evidence=self.evidence), indent=2)
        elif target.suffix.lower() == ".html":
            cards = []
            for scene, image in zip(self.scenes, self._images):
                notes = "".join(f"<li>{escape(issue)}</li>" for issue in scene["issues"])
                cards.append(f"""<article><img alt="Scene {scene['scene']}" src="data:image/jpeg;base64,{image}">
<h2>Scene {scene['scene']} · {scene['time']:.2f}s</h2>
<p>{escape(scene['action'])} · {escape(scene['visual_check'])}</p><ul>{notes}</ul></article>""")
            tips = "".join(f"<li>{escape(t)}</li>" for t in self.recommendations)
            notes = "".join(f"<li>{escape(t)}</li>" for t in self.issues)
            body = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Showflow review</title>
<style>body{{font:16px/1.5 system-ui;color:#142542;background:#f5f8fc;max-width:1200px;margin:4% auto;padding:1rem}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:1rem}}
article{{background:white;border:1px solid #d3ddec;border-radius:12px;overflow:hidden}}
img{{width:100%}}h2,article p{{margin:1rem}}h2{{font-size:1.1rem;color:#165ac2}}</style>
<h1>Showflow recording review</h1><p>{escape(self.evidence['capture_method'])} ·
{escape(self.evidence['authenticity'])} · {len(cards)} scenes · {len(self.issues)} flags</p>
<p>Each image samples the exported video near the end of a scene. Check the actual result, including any text that also appears in captions.</p>
<main>{''.join(cards)}</main><h2>Review notes</h2><ul>{notes}</ul><ul>{tips}</ul></html>"""
        else:
            raise ValueError("Choose .html or .json")
        with open(target, "x", encoding="utf-8",
                  opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            stream.write(body)
        return target


def review(path, size, modified, stats, evidence, assertions, expected, ocr):
    stat = path.stat()
    if (stat.st_size, stat.st_mtime_ns) != (size, modified):
        raise ValueError("The exported movie changed. Export again before review.")
    timing = stats.get("scene_timing")
    if not timing:
        duration = float(_run("ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(path)))
        timing = [dict(start=0, end=duration, scene=1)]
    if expected is None:
        expected = {}
    if not isinstance(expected, dict) or any(
        type(i) is not int or not 1 <= i <= len(timing) or not isinstance(t, str) or not t.strip()
        for i, t in expected.items()
    ):
        raise ValueError("Map one-based output scene numbers to nonempty expected text")
    engine = shutil.which("tesseract") if ocr else None
    qa = {}
    if "qa_flags" in stats:
        qa = stats["review_issues"]
    rows, images = [], []
    issues = list(evidence["warnings"])
    tips = [_advice(issue) for issue in issues]
    for i, timing_row in enumerate(timing, 1):
        source = timing_row["scene"]
        start, end = timing_row["start"], timing_row["end"]
        at = max(start, end - min(.35, (end - start) / 3))
        raw = _sample(path, at)
        phrases = list(assertions.get(source, []))
        if i in expected:
            phrases.append(expected[i])
        result = _check(raw, phrases, engine)
        if result == "Text match" and i in stats.get("review_captions", {}):
            caption = " " + " ".join(_words(plain(stats["review_captions"][i]))) + " "
            if any(" " + " ".join(_words(t)) + " " in caption for t in phrases):
                result = "Text also present in caption"
        flags = list(qa.get(i, []))
        if result not in ("Text match", "No text assertion"):
            flags.append(result)
        with Image.open(BytesIO(raw)) as frame:
            low, high = frame.convert("L").getextrema()
            if high - low < 3:
                flags.append("Blank sample")
            frame.thumbnail((960, 540))
            buf = BytesIO()
            frame.convert("RGB").save(buf, "JPEG", quality=88)
            images.append(b64encode(buf.getvalue()).decode("ascii"))
        events = evidence["events"]
        action = events[source - 1]["action"] if stats and source <= len(events) else "desktop"
        rows.append(dict(scene=i, source_scene=source, start=start, end=end, time=at,
                         action=action, visual_check=result, issues=flags))
        issues.extend(f"Scene {i}: {flag}" for flag in flags)
        tips.extend(_advice(flag) for flag in flags)
    return ReviewReport(rows, issues, list(dict.fromkeys(tips)), evidence, images)
