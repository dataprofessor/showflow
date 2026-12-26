"""Local secret detection. No recognized text is written to a report."""
import csv
from dataclasses import dataclass
from io import StringIO
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

if __package__:
    from .credentials import child_env
else:
    from credentials import child_env


# Shared by Python, browser JS and local OCR. Recognize assignments and
# distinctive provider prefixes without treating every long ID as a credential.
LABEL = r"(?:api[ _-]?(?:key|token|secret)|access[ _-]?(?:key|token)|auth[ _-]?token|refresh[ _-]?token|client[ _-]?secret|password|passwd|secret|token|authorization|private[ _-]?key)"
SECRET = (
    r"(?:sk-(?:proj-|ant-)?[a-z0-9_-]{12,}|(?:gh[pousr]_|github_pat_|xox[baprs]-|sk_live_)[a-z0-9_-]{10,}"
    r"|AKIA[A-Z0-9]{16}|AIza[0-9a-z_-]{25,}|eyJ[\w-]{8,}\.[\w-]{5,}\.[\w-]+"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|Bearer\s+[\w.+/=-]{6,}"
    # Ordinary phrases such as "basic concepts" are common in tutorials.
    # Authorization headers also match the assignment rule below.
    r"|(?:^|[\r\n])\s*Basic\s+[a-z0-9+/]{12,}={0,2}"
    r"|\bBasic\s+(?=[a-z0-9+/]*[0-9+/=])[a-z0-9+/]{4,}={0,2}"
    r"|://[^/\s:@]+:[^/\s@]+@|" + LABEL + r"""["']?\s*[:=]\s*["']?[^\s"']+)"""
)
_PATTERN = re.compile(SECRET, re.I)


def scrub(text):
    return "[redacted]" if _PATTERN.search(text) else text


def clean(value):
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, dict):
        return {k: "[redacted]" if re.fullmatch(LABEL, str(k), re.I) else clean(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


@dataclass(frozen=True)
class Privacy:
    mode: str = "mask"
    selectors: tuple = ()

    def __post_init__(self):
        if self.mode not in ("mask", "blur"):
            raise ValueError("Choose mask or blur")
        if not isinstance(self.selectors, (tuple, list)) or not all(
                isinstance(s, str) and s.strip() for s in self.selectors):
            raise ValueError("Provide a list or tuple of CSS selectors")

    def _script(self):
        options = json.dumps([self.mode, self.selectors, LABEL, SECRET])
        return f"({_INSTALL})({options})"


# CSS follows scrolling, zoom and typing without moving the page layout.
# Markings persist for this document to avoid revealing a prefix on deletion.
_INSTALL = r"""([mode, selectors, label, pattern]) => {
  if (window.__sfPrivacy) { window.__sfPrivacy.scan(); return; }
  const key = new RegExp(label, "i"), secret = new RegExp(pattern, "i");
  const sheet = new CSSStyleSheet();
  const attr = 'data-showflow-private';
  const rule = mode === 'blur' ? 'filter:blur(12px)!important;' :
    'background:#343942!important;color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;filter:brightness(0.35) contrast(0)!important;';
  sheet.replaceSync('['+attr+']{transition:none!important;animation:none!important;'+rule+'}');
  const marked = new Set();
  const standalone = new RegExp('^\\s*'+label+'\\s*[:=]?\\s*$', 'i');
  function mark(el) {
    if (!el) return;
    if (!el.hasAttribute(attr)) el.setAttribute(attr, '');
    marked.add(el);
  }
  function scan() {
    if (!document.adoptedStyleSheets.includes(sheet))
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    for (const selector of selectors) document.querySelectorAll(selector).forEach(mark);
    for (const el of document.querySelectorAll('input,textarea,[contenteditable=true]')) {
      const hint = [el.name, el.id, el.type, el.autocomplete, el.placeholder,
        el.getAttribute("aria-label"), ...(el.getAttribute("aria-labelledby") || "").split(/\s+/).map(id => document.getElementById(id)?.textContent), ...Array.from(el.labels || [], l => l.textContent)].join(' ');
      if (key.test(hint) || /one-time-code|cc-number|cc-csc/i.test(hint) ||
          secret.test(el.value || el.textContent)) mark(el);
    }
    if (!document.body) return;
    const it = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = it.nextNode())) {
      const el = node.parentElement;
      if (!el || /^(SCRIPT|STYLE|NOSCRIPT)$/.test(el.tagName)) continue;
      if (secret.test(node.data)) mark(el);
      if (el.nextElementSibling && standalone.test(node.data))
        mark(el.nextElementSibling);
    }
    for (const el of document.querySelectorAll('pre,code')) {
      if (secret.test(el.textContent)) mark(el);
    }
  }
  scan();
  const observer = new MutationObserver(scan);
  observer.observe(document, {subtree:true, childList:true, characterData:true, attributes:true,
    attributeFilter:['value','type','id','name','placeholder','autocomplete',"aria-label","aria-labelledby","class"]});
  document.addEventListener('input', scan, true);
  window.__sfPrivacy = {scan, dispose() {
    observer.disconnect();
    document.removeEventListener('input',scan,true);
    marked.forEach(el => el.removeAttribute(attr));
    document.adoptedStyleSheets = document.adoptedStyleSheets.filter(s => s !== sheet);
    delete window.__sfPrivacy;
  }};
}"""


def _boxes(tsv, width, height):
    lines = {}
    for row in csv.DictReader(StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] != "5" or not row["text"]:
            continue
        key = tuple(row[k] for k in ("page_num", "block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append(row)
    for words in lines.values():
        line = " ".join(w["text"] for w in words)
        if not (_PATTERN.search(line) or _PATTERN.search(line.replace(" ", ""))):
            continue
        # Cover the entire recognized line, including tokens split into words.
        x = max(0, min(int(w["left"]) for w in words) - 12)
        y = max(0, min(int(w["top"]) for w in words) - 8)
        right = min(width, max(int(w["left"]) + int(w["width"]) for w in words) + 12)
        bottom = min(height, max(int(w["top"]) + int(w["height"]) for w in words) + 8)
        if x < right and y < bottom:
            yield x, y, right-x, bottom-y


def _run(*cmd, data=None):
    return subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, env={**child_env(), "OMP_THREAD_LIMIT": "1"}).stdout


def redact_video(source, output, *, regions=(), mode="mask", auto=True,
                 interval=.5, keep_audio=False, incremental=False):
    """Create a separate MP4. Apply detected and manual pixel boxes throughout."""
    Privacy(mode)
    src, dst = Path(source).resolve(), Path(output).absolute()
    if dst.suffix.lower() != ".mp4" or not math.isfinite(interval) or interval <= 0:
        raise ValueError("Choose MP4 and a positive sampling interval")
    if dst.exists():
        raise FileExistsError(dst)
    engine = shutil.which("tesseract")
    if auto and not engine:
        raise RuntimeError("Automatic video redaction requires local Tesseract")
    info = json.loads(_run("ffprobe", "-v", "error", "-select_streams", "v:0",
                           "-show_entries", "stream=width,height:stream_side_data=rotation",
                           "-of", "json", str(src)))["streams"][0]
    w, h = info["width"], info["height"]
    if any(s.get("rotation", 0) % 180 for s in info.get("side_data_list", [])):
        w, h = h, w
    boxes = set()
    for x, y, bw, bh in regions:
        if not all(type(n) is int for n in (x, y, bw, bh)) or not (
                0 <= x < x+bw <= w and 0 <= y < y+bh <= h):
            raise ValueError("Regions must be integer (x, y, width, height) inside the frame")
        boxes.add((x, y, bw, bh))
    samples = scans = pixels = 0
    previous = None
    if auto:
        from PIL import Image
        if __package__:
            from .observation import changed
        else:
            from observation import changed
        cmd = ["ffmpeg", "-v", "error", "-xerror", "-i", str(src), "-vf",
               f"select=isnan(prev_selected_t)+gte(t-prev_selected_t\\,{interval})",
               "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, env=child_env()) as proc:
            try:
                while raw := proc.stdout.read(w*h):
                    if len(raw) != w*h:
                        raise ValueError("Incomplete frame")
                    samples += 1
                    current = Image.frombytes("L", (w, h), raw)
                    delta = changed(previous, current)
                    previous = current
                    if delta is None:
                        continue
                    # Keep full lines, including a label far from its value.
                    top, bottom = 0, h
                    if incremental and scans % 8 and delta[3]-delta[1] < h//2:
                        top, bottom = max(0, delta[1]-96), min(h, delta[3]+96)
                    data = f"P5\n{w} {bottom-top}\n255\n".encode() + raw[w*top:w*bottom]
                    tsv = _run(engine, "stdin", "stdout", "--psm", "11", "tsv", data=data)
                    boxes.update((x, y+top, bw, bh) for x,y,bw,bh in
                                 _boxes(tsv.decode(), w, bottom-top))
                    scans += 1
                    pixels += w*(bottom-top)
                if proc.wait() or not samples:
                    raise ValueError("Video scan failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
    if not boxes:
        raise ValueError("No regions detected. Check manually and specify pixel regions.")
    filters = []
    last = "0:v:0"
    for i, (x, y, bw, bh) in enumerate(sorted(boxes)):
        if mode == "mask":
            filters.append(f"[{last}]drawbox=x={x}:y={y}:w={bw}:h={bh}:color=black:t=fill[v{i}]")
        else:
            filters.append(f"[{last}]split[a{i}][b{i}];[b{i}]crop={bw}:{bh}:{x}:{y}:exact=1,"
                           f"gblur=sigma=15[blur{i}];[a{i}][blur{i}]overlay={x}:{y}[v{i}]")
        last = f"v{i}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        path = Path(tmp)/"redacted.mp4"
        script = Path(tmp)/"filters"
        script.write_text(";".join(filters))
        audio = ["-map", "0:a:0?", "-c:a", "aac"] if keep_audio else ["-an"]
        _run("ffmpeg", "-v", "error", "-xerror", "-i", str(src), "-filter_complex_script",
             str(script), "-map", f"[{last}]", *audio, "-map_metadata", "-1", "-map_chapters",
             "-1", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-movflags",
             "+faststart", str(path))
        with dst.open("xb") as out, path.open("rb") as video:
            shutil.copyfileobj(video, out)
    return dict(samples=samples, ocr_scans=scans, ocr_pixels=pixels, regions=sorted(boxes), mode=mode, audio=keep_audio)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(prog="showflow redact", description=redact_video.__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--region", dest="regions", nargs=4, type=int, action="append",
                        default=[], metavar=("X", "Y", "WIDTH", "HEIGHT"))
    parser.add_argument("--mode", choices=("mask", "blur"), default="mask")
    parser.add_argument("--interval", type=float, default=.5)
    parser.add_argument("--incremental", action="store_true",
                        help="OCR changed lines with context. Review for missed text.")
    parser.add_argument("--no-auto", dest="auto", action="store_false")
    parser.add_argument("--keep-audio", action="store_true")
    print(json.dumps(redact_video(**vars(parser.parse_args(argv)))))


def suspected(image):
    """OCR a sampled frame locally. Return a flag without retaining recognized text."""
    from io import BytesIO
    engine=shutil.which("tesseract")
    if not engine:
        raise RuntimeError("Install Tesseract for qa='privacy'")
    buf=BytesIO()
    sample=image.resize((2*image.width,2*image.height))
    sample.save(buf,"PNG")
    tsv=_run(engine,"stdin","stdout","--psm","11","tsv",data=buf.getvalue())
    return any(_boxes(tsv.decode(errors="replace"),*sample.size))
