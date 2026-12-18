"""Original desktop choreography adapted for a prearranged, isolated X11 session."""
from contextlib import contextmanager
from types import SimpleNamespace
import ctypes as c
import math
import os
import subprocess
import sys
import time
from pathlib import Path


@contextmanager
def chart_demo(*, background=None):
    display, editor, browser = prepare_demo()
    if background is not None:
        if background != "blue-green":
            raise ValueError("Choose blue-green or leave the desktop unchanged")
        stage = Path(__file__).resolve().parents[2] / "src/showflow/_stage.py"
        subprocess.run([sys.executable, stage, str(editor), str(browser), background],
                       env=dict(os.environ, DISPLAY=display), check=True)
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

    def replace_color(color):
        if len(color) != 6 or set(color.lower()) - set("0123456789abcdef"):
            raise ValueError("Expected six hex digits")
        move(487, 598, .95, -18)
        time.sleep(.22)
        button(1)
        try:
            time.sleep(.1)
            move(594, 600, .62, -2)
            time.sleep(.09)
        finally:
            button(0)
        time.sleep(.55)
        move(661, 636, .4, 8)
        for char, pause in zip(color.lower(), [.13, .21, .18, .11, .1, .42]):
            press(char, "Shift_L" if char.isalpha() else None)
            time.sleep(pause)

    def save():
        press("s", "Control_L")
        time.sleep(2.85)

    def hover(day):
        points = {"Thursday": (1712, 516, 1.45, -64, 1.8),
                  "Friday": (1880, 613, .85, 20, 1.15)}
        a, b, seconds, arc, hold = points[day]
        move(a, b, seconds, arc)
        time.sleep(hold)

    try:
        x.XSetInputFocus(d, editor, 2, 0)
        pos(px, py)
        time.sleep(.4)
        yield SimpleNamespace(display=display, replace_color=replace_color,
                              save=save, hover=hover)
    finally:
        x.XCloseDisplay(d)


def prepare_demo():
    display = os.environ["DEMO_DISPLAY"]
    if display.split(".")[0] == os.getenv("DISPLAY", "").split(".")[0]:
        raise SystemExit("Use a separate disposable X11 display")
    if Path("take.mp4").exists() or '#22C55E' not in Path("daily-visits/app.py").read_text():
        raise SystemExit("Prepare a fresh demo folder with the green chart")
    tree = subprocess.check_output(["xwininfo", "-display", display, "-root", "-tree"], text=True)
    editors = [line for line in tree.splitlines() if "Visual Studio Code" in line
               and "app.py" in line and "1920x1760+96+96 " in line]
    browsers = [line for line in tree.splitlines()
                if "Chrome" in line and "1920x1760+2064+96 " in line]
    if len(editors) != 1 or len(browsers) != 1:
        raise SystemExit("Check the demo window titles and geometry")
    return display, int(editors[0].split()[0], 16), int(browsers[0].split()[0], 16)
