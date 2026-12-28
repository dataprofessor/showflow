"""Operator-enabled, local OCR for image-only button labels."""

import csv
import io
import shutil
import subprocess

from .browser_safety import reject, review_text


def read_button(locator):
    if not (exe := shutil.which("tesseract")):
        raise RuntimeError("Install Tesseract with English data for visual controls")
    if not locator.evaluate("""e=>{
        const r=e.getBoundingClientRect();
        return e.localName==='button' && !e.innerText.trim() && !e.getAttribute('aria-label')
          && !e.querySelector('input,iframe,[data-showflow-private]')
          && r.width<=600 && r.height<=180 && r.top>=0 && r.bottom<=innerHeight
          && r.left>=0 && r.right<=innerWidth
          && e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
    }"""):
        reject()
    image = locator.screenshot(timeout=1500)
    try:
        data = subprocess.run(
            [exe, "stdin", "stdout", "-l", "eng", "--psm", "7", "tsv"],
            input=image,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Local button recognition failed") from None
    parts = []
    for row in csv.DictReader(io.StringIO(data.stdout.decode()), delimiter="\t"):
        if row["level"] == "5" and row["text"].strip():
            if float(row["conf"]) < 85:
                reject()
            parts.append(row["text"].strip())
    label = " ".join(parts)
    review_text(label, action=True)
    return label
