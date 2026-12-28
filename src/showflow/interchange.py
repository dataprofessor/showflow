"""Local HyperFrames composition from a clean master and explicit source files."""
from html import escape
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from .credentials import child_env


def export_hyperframes(movie, folder, *, captions=(), assets=()):
    """Copy media without transcoding. Cue times are seconds on the final movie clock."""
    from .lesson import write_tracks
    from .privacy import scrub

    source, dest = Path(movie), Path(folder)
    if dest.exists():
        raise FileExistsError(dest)
    if source.suffix.lower() != ".mp4" or source.is_symlink() or not source.is_file():
        raise ValueError("Use a local clean MP4 master")
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,avg_frame_rate,start_time:format=duration",
        "-of", "json", str(source.resolve())], env=child_env()))
    video, = [s for s in data["streams"] if s["codec_type"] == "video"]
    w, h = video["width"], video["height"]
    duration = float(data["format"]["duration"])
    cues = []
    prev = 0
    for row in captions:
        start, end = float(row["start"]), float(row["end"])
        text = row["caption"].strip()
        if not (prev <= start < end <= duration + .0005 and text and scrub(text) == text):
            raise ValueError("Use ordered, non-overlapping, public captions within the movie")
        cues.append(dict(start=start, end=end, caption=text))
        prev = end
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid movie duration")
    lines = ['<!doctype html><meta charset="utf-8">',
             '<style>body{margin:0;background:black}#stage{position:relative;overflow:hidden;'
             f'width:{w}px;height:{h}px}}video{{display:block;width:100%;height:100%}}'
             f'.caption{{position:absolute;bottom:4%;left:4%;max-width:88%;font:{h/32}px system-ui;'
             'color:white;background:rgba(0,0,0,.58);padding:.25em .5em;border-radius:.2em}</style>',
             f'<div id="stage" data-composition-id="showflow" data-no-timeline data-width="{w}" data-height="{h}" '
             f'data-start="0" data-duration="{duration}">',
             f'<video id="master" class="clip" data-start="0" data-duration="{duration}" '
             'data-track-index="0" src="master.mp4" muted playsinline></video>']
    if any(s["codec_type"] == "audio" for s in data["streams"]):
        lines.append(f'<audio id="sound" class="clip" data-start="0" data-duration="{duration}" '
                     'data-track-index="2" data-volume="1" src="master.mp4"></audio>')
    for i, cue in enumerate(cues):
        length = cue["end"] - cue["start"]
        lines.append(f'<div id="cue-{i}" class="clip caption" data-start="{cue["start"]}" '
                     f'data-duration="{length:.6f}" data-track-index="1">{escape(cue["caption"])}</div>')
    lines.append('</div>')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp) / "project"
        (root / "sources").mkdir(parents=True)
        shutil.copyfile(source, root / "master.mp4")
        for item in assets:
            path = Path(item)
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in {
                    ".mp4", ".mov", ".webm", ".wav", ".mp3", ".png", ".jpg", ".jpeg"}:
                raise ValueError("Supply individual local source media files")
            with path.open("rb") as src, (root / "sources" / path.name).open("xb") as dst:
                shutil.copyfileobj(src, dst)
        write_tracks(root / "captions.mp4", ("srt", "vtt"), cues, cues)
        (root / "index.html").write_text("\n".join(lines), encoding="utf-8")
        (root / "captions.json").write_text(json.dumps(cues, indent=2), encoding="utf-8")
        root.rename(dest)
    return dest / "index.html"
