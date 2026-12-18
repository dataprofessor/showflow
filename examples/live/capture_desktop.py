"""Original desktop choreography adapted for a prearranged, isolated X11 session."""
import ctypes as c
import math
import os
import subprocess
import time
from pathlib import Path


def capture(display, editor):
    x = c.CDLL("libX11.so.6")
    xt = c.CDLL("libXtst.so.6")
    x.XOpenDisplay.restype = c.c_void_p
    d = c.c_void_p(x.XOpenDisplay(display.encode()))
    if not d:
        raise RuntimeError("Cannot open the demo display")

    def pos(a, b):
        xt.XTestFakeMotionEvent(d, 0, round(a * 2), round(b * 2), 0)
        x.XFlush(d)

    def button(state):
        xt.XTestFakeButtonEvent(d, 1, state, 0)
        x.XFlush(d)

    def key(name, state):
        code = x.XKeysymToKeycode(d, x.XStringToKeysym(name.encode()))
        if not code:
            raise ValueError(name)
        xt.XTestFakeKeyEvent(d, code, state, 0)
        x.XFlush(d)

    def press(name, modifier=None):
        if modifier:
            key(modifier, 1)
        key(name, 1)
        time.sleep(.055)
        key(name, 0)
        if modifier:
            key(modifier, 0)

    px, py = 410, 440

    def move(a, b, seconds, arc=0):
        nonlocal px, py
        start = time.monotonic()
        while True:
            p = min(1, (time.monotonic() - start) / seconds)
            u = p * p * (3 - 2 * p)
            pos(px + (a - px) * u, py + (b - py) * u + math.sin(math.pi * u) * arc)
            if p >= 1:
                break
            time.sleep(.005)
        px, py = a, b

    x.XSetInputFocus(d, editor, 2, 0)
    pos(px, py)
    time.sleep(.4)
    video = subprocess.Popen([
        "ffmpeg", "-n", "-loglevel", "warning", "-f", "x11grab",
        "-draw_mouse", "1", "-framerate", "60", "-video_size", "4080x1952",
        "-i", display, "-vf", "scale=2040:976:flags=bilinear",
        "-c:v", "libx264", "-threads", "3", "-preset", "ultrafast",
        "-crf", "9", "-pix_fmt", "yuv420p", "take.mp4",
    ], stdin=subprocess.PIPE)
    try:
        time.sleep(1.4)
        if video.poll() is not None:
            raise RuntimeError("Desktop capture failed to start")
        move(704, 694, .95, -18)
        time.sleep(.22)
        button(1)
        try:
            time.sleep(.1)
            move(811, 696, .62, -2)
            time.sleep(.09)
        finally:
            button(0)
        time.sleep(.55)
        move(878, 732, .4, 8)
        for char, pause in zip("3a8eee", [.13, .21, .18, .11, .1, .42]):
            press(char, "Shift_L" if char.isalpha() else None)
            time.sleep(pause)
        press("s", "Control_L")
        time.sleep(2.85)
        move(1712, 516, 1.45, -64)
        time.sleep(1.8)
        move(1880, 613, .85, 20)
        time.sleep(1.15)
    finally:
        video.communicate(b"q")
        x.XCloseDisplay(d)
    if video.returncode:
        raise subprocess.CalledProcessError(video.returncode, video.args)


if __name__ == "__main__":
    display = os.environ["DEMO_DISPLAY"]
    if display.split(".")[0] == os.getenv("DISPLAY", "").split(".")[0]:
        raise SystemExit("Use a separate disposable X11 display")
    if Path("take.mp4").exists() or '#F47C48' not in Path("daily-visits/app.py").read_text():
        raise SystemExit("Prepare a fresh demo folder with the orange chart")
    tree = subprocess.check_output(["xwininfo", "-display", display, "-root", "-tree"], text=True)
    editors = [line for line in tree.splitlines() if "Visual Studio Code" in line
               and "app.py" in line and "1920x1760+96+96 " in line]
    if len(editors) != 1 or not any("Chrome" in line and "1920x1760+2064+96 " in line
                                    for line in tree.splitlines()):
        raise SystemExit("Check the demo window titles and geometry")
    capture(display, int(editors[0].split()[0], 16))
