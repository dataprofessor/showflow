"""Local, read-only checks for the browser recorder and optional voice data."""
from pathlib import Path
import shutil
import subprocess
import sys

from . import stock_voice
from .credentials import child_env


def python_version():
    if not (3, 11) <= sys.version_info[:2] < (3, 14):
        raise RuntimeError("Use Python 3.11–3.13.")
    return sys.version.split()[0]


def command(*args):
    return subprocess.run(args, check=True, timeout=15, env=child_env(),
                          capture_output=True, text=True, errors="replace").stdout


def ffmpeg():
    for flag, feature in (("-encoders", "libx264"), ("-filters", "drawtext")):
        listing = command("ffmpeg", "-hide_banner", flag)
        if not any(row.split()[1:2] == [feature] for row in listing.splitlines()):
            raise RuntimeError(f"FFmpeg lacks {feature}.")
    return "libx264 and drawtext available"


def chromium():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=shutil.which("chromium"),
                                timeout=15000, env=child_env()) as browser:
            browser.new_page().screenshot()
            return browser.version


def pillow():
    from PIL import Image, ImageFont

    ImageFont.truetype(str(Path(__file__).with_name("fonts") / "UbuntuSans.ttf"), 12)
    return Image.__version__


def kokoro():
    from kokoro_onnx import Kokoro
    return Kokoro.__name__ + " runtime installed"


def run():
    failed = False
    checks = [
        ("Python", python_version, "Create a supported virtual environment."),
        ("FFmpeg", ffmpeg, "Install FFmpeg with libx264 and drawtext on PATH."),
        ("FFprobe", lambda: command("ffprobe", "-version").splitlines()[0],
         "Install FFprobe alongside FFmpeg on PATH."),
        ("Pillow", pillow, "Reinstall Showflow and Pillow."),
        ("Chromium", chromium, "Run python -m playwright install chromium."),
        ("Kokoro ONNX", kokoro, "Run python -m pip install kokoro-onnx==0.6.1."),
    ]
    for label, check, fix in checks:
        try:
            detail = check()
        except Exception as exc:
            failed = True
            reason = str(exc).strip().splitlines()
            print(f"[FAIL] {label} — {reason[0] if reason else type(exc).__name__} {fix}")
        else:
            print(f"[OK] {label} — {detail}")

    try:
        valid = all(stock_voice.valid(stock_voice.HOME / name, digest)
                    for name, digest in stock_voice.FILES.items())
    except OSError:
        valid = False
    if valid:
        print("[OK] Local narration files — checksums verified")
    else:
        print("[OPTIONAL] Local narration files missing or damaged. Run showflow download.")
    return int(failed)
