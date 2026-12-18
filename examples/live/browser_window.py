"""Record an actual Chromium window on a private Linux X11 display."""
from contextlib import contextmanager
import ctypes as c
import math
import os
import sys
import time

from playwright.sync_api import sync_playwright


@contextmanager
def browser_window(url):
    # Never capture the user's normal desktop or reuse their browser profile.
    if sys.argv[1:] != ["--private-display"]:
        os.execvp("xvfb-run", ["xvfb-run", "-a", "-s", "-screen 0 1280x800x24",
                               sys.executable, sys.argv[0], "--private-display"])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False, executable_path=os.environ.get("SHOWFLOW_CHROME"),
            args=["--window-position=0,0", "--window-size=1280,800", "--disable-infobars"],
        )
        page = browser.new_page(no_viewport=True)
        page.set_default_timeout(9000)
        page.goto(url, wait_until="domcontentloaded")
        page.locator("h1").first.wait_for()
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(1600)
        mouse = Pointer(page)
        try:
            yield page, mouse, os.environ["DISPLAY"]
        finally:
            mouse.close()
            browser.close()


class Pointer:
    """Move the real X11 pointer to a Playwright locator before clicking."""
    def __init__(self, page):
        self.page = page
        self.x11 = c.CDLL("libX11.so.6")
        self.xt = c.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.restype = c.c_void_p
        self.display = c.c_void_p(self.x11.XOpenDisplay(None))
        if not self.display:
            raise RuntimeError("Cannot open the recording display")
        self.x, self.y = 640, 400

    def close(self):
        self.x11.XCloseDisplay(self.display)

    def move(self, target):
        target.wait_for()
        box = target.bounding_box()
        x = box["x"] + box["width"] / 2
        y = box["y"] + box["height"] / 2
        if not target.evaluate("(el, xy) => el.contains(document.elementFromPoint(...xy))", [x, y]):
            raise RuntimeError(f"Target outside the viewport or covered: {target}")
        left, top = self.page.evaluate("[screenX, screenY + outerHeight - innerHeight]")
        start = time.monotonic()
        for i in range(49):
            t = i / 48
            k = t*t*(3-2*t)
            px = self.x + (x + left - self.x)*k
            py = self.y + (y + top - self.y)*k - 24*math.sin(math.pi*k)
            self.xt.XTestFakeMotionEvent(self.display, 0, round(px), round(py), 0)
            self.x11.XFlush(self.display)
            time.sleep(max(0, start + (i+1)/60 - time.monotonic()))
        self.x, self.y = px, py
        self.page.wait_for_timeout(280)

    def click(self, target):
        self.move(target)
        for state in (1, 0):
            self.xt.XTestFakeButtonEvent(self.display, 1, state, 0)
            self.x11.XFlush(self.display)
            time.sleep(.08)

    def scroll(self, target, pixels=536):
        self.move(target)
        self.page.mouse.move(self.x, self.y - self.page.evaluate("outerHeight - innerHeight"))
        for delta in (12, 24, 48, 72, 90, 88, 72, 54, 36, 22, 12, 6):
            self.page.mouse.wheel(0, delta * pixels / 536)
            self.page.wait_for_timeout(50)
