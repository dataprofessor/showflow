"""Capture a live VS Code edit and its result in an existing browser."""
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
from time import monotonic

from PIL import Image

from .desktop import UI_SCALE, workbench_frame
from .layout import paired_wallpaper, rounded_mask
from .record import trajectory


def widths(ratio):
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not .4 <= ratio <= .6:
        raise ValueError("Choose a left window ratio between 0.4 and 0.6")
    left = round(1900 * ratio)
    return left, 1900 - left


def screenshot(page):
    return Image.open(BytesIO(workbench_frame(page, 95))).convert("RGB")


class LayoutPointer:
    """Measure drag input in Chromium without ever recording the input surface."""

    def __init__(self, browser):
        self.browser = browser

    @contextmanager
    def capture(self):
        page = self.page = self.browser.new_page(viewport={"width": 1920, "height": 1080})
        try:
            page.evaluate("""() => {
                for (const type of ['mousemove','mousedown','mouseup']) {
                    addEventListener(type, e => {
                        if (e.isTrusted) window.lastInput = [e.clientX, e.clientY, e.buttons]
                    })
                }
            }""")
            yield
        finally:
            page.close()

    def button(self, down):
        if down:
            self.page.mouse.down()
        else:
            self.page.mouse.up()

    def sample(self, x, y, held):
        self.page.mouse.move(round(x), round(y))
        event = self.page.evaluate("window.lastInput")
        if not event or event[2] != int(held):
            raise RuntimeError("Layout drag lost pointer input")
        return tuple(event[:2])


class Pair:
    def __init__(self, rec, names, ratio):
        self.left, self.right = widths(ratio)
        if not isinstance(names, (list, tuple)) or len(names) != 2:
            raise ValueError("Supply the active editor and an open browser window")
        self.editor_name, self.browser_name = names
        self.editor = rec._native()
        if not self.editor or self.editor.surface != "editor" or self.editor_name != rec._active_window:
            raise ValueError("Switch to the named editor before arranging windows")
        self.page, self.guard = rec._windows.get(self.browser_name, (None, None))
        if not self.page or self.page.is_closed() or self.page.url == "about:blank":
            raise ValueError("Choose an open browser window with a live page")
        self.guard.inspect(self.page)
        self.rec, self.cap = rec, rec.cap
        self.k = rec.scale
        self.size = (1920*self.k, 1080*self.k)
        self.viewport = self.page.viewport_size
        self.background = paired_wallpaper(self.cap.layout, self.k)
        self.hidden = False
        self.final = None
        self.bar = None

    def metrics(self, width):
        # Window width changes, but the display density and font size do not.
        self.editor.page._metrics.send("Emulation.setDeviceMetricsOverride", dict(
            width=round(width/UI_SCALE), height=round(1080/UI_SCALE),
            deviceScaleFactor=self.k*UI_SCALE, mobile=False))

    def prepare(self):
        p = self.editor.page
        self.sidebar = p.locator(".part.sidebar").first
        # Predict the space recovered from the sidebar without changing the
        # editor during preflight. A failed fit leaves the real window alone.
        required = p.evaluate("""() => {
            const pane=document.querySelector('.monaco-editor .editor-scrollable');
            if (!pane) return null;
            const sidebar=document.querySelector('.part.sidebar');
            const recovered=sidebar?.getBoundingClientRect().width || 0;
            const margin=innerWidth-pane.getBoundingClientRect().right+8;
            const ends=[...pane.querySelectorAll('.view-line')].map(line=>{
                const r=document.createRange(); r.selectNodeContents(line);
                return r.getBoundingClientRect().right;
            });
            return Math.max(0,...ends)+margin-recovered;
        }""")
        if required is None or required > round(self.left/UI_SCALE):
            return False
        self.page.set_viewport_size(dict(width=self.right*self.k, height=self.viewport["height"]))
        self.page.wait_for_timeout(550)
        return (self.cap.layout.geometry(1)[3] >= 800
                and self.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"))

    def toggle_sidebar(self, opening, *, visible=True):
        page = self.editor.page
        button = page.locator('.part.titlebar [aria-label^="Toggle Primary Side Bar"]').first
        button.wait_for(state="visible", timeout=4000)
        if visible:
            box = button.bounding_box()
            dest = (box["x"]+box["width"]/2, box["y"]+box["height"]/2)
            xy = tuple(round(v*UI_SCALE) for v in dest)
            fps = self.cap.fps
            index = self.store(screenshot(page))
            for x,y in trajectory(*self.editor.xy, *xy, 1, self.rec.plan["cursor_speed"], fps):
                page.mouse.move(x/UI_SCALE, y/UI_SCALE)
                self.point(index, (round(x),round(y)), "arrow", 1/fps)
            page.mouse.move(*dest)
            self.point(self.store(screenshot(page)),xy,"arrow",.13)
            page.mouse.down()
            try:
                self.point(self.store(screenshot(page)),xy,"arrow",.09)
            finally:
                page.mouse.up()
        else:
            button.click(timeout=4000)
        self.sidebar.wait_for(state="visible" if opening else "hidden", timeout=4000)
        self.hidden = not opening
        if visible:
            self.point(self.store(screenshot(page)),xy,"arrow",.26)
            # Park the real pointer off the toolbar during the X11 edge grab.
            page.mouse.move(1920/UI_SCALE-1,365/UI_SCALE)

    def restore(self, *, show_editor=False):
        self.metrics(1920)
        if self.hidden:
            self.toggle_sidebar(True, visible=show_editor)
        if not self.page.is_closed():
            self.page.set_viewport_size(self.viewport)
            self.page.wait_for_timeout(450)

    def toolbar(self, width):
        toolbar = self.cap.toolbar
        if not toolbar.top:
            return None
        toolbar.sync(self.page)
        tab = toolbar.tab
        original = tab.viewport_size
        try:
            tab.set_viewport_size(dict(width=width, height=toolbar.height))
            tab.evaluate("model => window.draw(model)", toolbar.model)
            return Image.open(BytesIO(tab.screenshot())).convert("RGB")
        finally:
            tab.set_viewport_size(original)

    def browser(self, width):
        self.guard.inspect(self.page)
        self.page.evaluate("window.__sfPrivacy?.scan()")
        if self.bar is None or self.bar.width != width*self.k:
            self.bar = self.toolbar(width)
        body = screenshot(self.page)
        image = Image.new("RGB", (width*self.k, self.size[1]))
        if self.bar:
            image.paste(self.bar, (0, 0))
        image.paste(body, (0, self.cap.toolbar.top))
        return image

    def place(self, canvas, image, x, y=0):
        mask = rounded_mask(image.size, (0,0,image.width-1,image.height-1), 16*self.k)
        canvas.paste(image, (x,y), mask)
        # PIL copies info shallowly on each drag frame. Keep its rectangles immutable.
        bounds = (x, y, x + image.width - 1, y + image.height - 1)
        canvas.info["windows"] = (*canvas.info.get("windows", ()), bounds)

    def compose(self):
        canvas = self.background.copy()
        self.place(canvas, self.editor_pixels(self.left), 0)
        self.place(canvas, self.browser(self.right), (self.left+20)*self.k)
        return canvas

    def store(self, image):
        buf = BytesIO()
        image.save(buf, "JPEG", quality=95, subsampling=0)
        data = buf.getvalue()
        if image.info.get("windows"):
            windows = self.rec.writer.info.setdefault("window_bounds", {})
            windows[sha256(data).hexdigest()] = image.info["windows"]
        i = self.cap.add(data)
        self.cap.cursor_samples[i] = None
        return i

    def point(self, index, xy, shape, seconds):
        k = self.k
        self.cap.cursor_overrides[len(self.cap.timeline)] = (xy[0]*k, xy[1]*k, shape)
        self.cap.hold(index, seconds)
        self.editor.xy = xy

    def drag(self, index, start, end, draw, *, move=False):
        """Approach, engage the border/title, follow the measured pointer and release."""
        fps = self.cap.fps
        speed = self.rec.plan["cursor_speed"]
        mouse = self.mouse
        hover, held = ("grab", "grabbing") if move else ("ew", "ew")
        with mouse.capture():
            for x,y in trajectory(*self.editor.xy, *start, 1, speed, fps):
                xy = mouse.sample(x,y,False)
                self.point(index, xy, "arrow", 1/fps)
            xy = mouse.sample(*start,False)
            self.point(index, xy, hover, .14)
            mouse.button(1)
            pressed = mouse.sample(*start,True)
            if move:
                index = self.store(draw(0,0))
            self.point(index, pressed, held, .09)
            previous = (0,0)
            for x,y in trajectory(*start, *end, 1, speed, fps, curve=.027 if move else .008):
                xy = mouse.sample(x,y,True)
                delta = (xy[0]-start[0], xy[1]-start[1] if move else 0)
                if delta != previous:
                    index = self.store(draw(*delta))
                    previous = delta
                self.point(index, xy, held, 1/fps)
            mouse.button(0)
            self.point(index, mouse.sample(*end,False), hover, .16)
        return index

    def editor_view(self, width):
        self.metrics(width)
        # Electron rounds the CSS viewport to whole pixels. Trim or extend
        # only the far edge so rounding cannot resample the code glyphs.
        return self.editor_pixels(width)

    def editor_pixels(self, width):
        frame = screenshot(self.editor.page)
        w = width*self.k
        if frame.width == w:
            return frame
        result = frame.crop((0,0,w,frame.height))
        if frame.width < w:
            edge = frame.crop((frame.width-1,0,frame.width,frame.height))
            result.paste(edge.resize((w-frame.width,frame.height)),(frame.width,0))
        return result

    def arrange(self):
        # The browser is behind Code until the exposed title bar is grabbed.
        k = self.k
        browser = self.browser(self.right)
        bx, by = self.left - 244, 24
        behind = self.background.copy()
        self.place(behind, browser, bx*k, by*k)
        if self.sidebar.is_visible():
            self.toggle_sidebar(False)
        full = screenshot(self.editor.page)

        def resize(dx,dy):
            canvas = behind.copy()
            self.place(canvas,self.editor_view(1920+dx),0)
            return canvas

        index = self.drag(self.store(full),(1916,365),(self.left-4,372),resize)
        base = self.background.copy()
        self.place(base,self.editor_pixels(self.left),0)

        def move(dx,dy):
            canvas = base.copy()
            self.place(canvas,browser,(bx+dx)*k,(by+dy)*k)
            return canvas

        # Take focus before moving. Use the free area beside the browser tab.
        tx = bx+self.right-125
        ty = by+min(26,self.cap.toolbar.height//4)
        if not self.cap.toolbar.top:
            ty = by+4
        self.drag(index,(tx,ty),(tx+self.left+20-bx,ty-by),move,move=True)

    def expand(self, browser):
        pair = self.compose()
        k = self.k
        if browser:
            base = self.background.copy()
            self.place(base,self.editor_pixels(self.left),0)
            def resize(dx,dy):
                width = self.right-dx
                self.page.set_viewport_size(dict(width=width*k,height=self.viewport["height"]))
                canvas = base.copy()
                self.place(canvas,self.browser(width),(1920-width)*k)
                return canvas
            self.drag(self.store(pair),(1920-self.right+4,380),(4,372),resize)
        else:
            def resize(dx,dy):
                canvas = pair.copy()
                self.place(canvas,self.editor_view(self.left+dx),0)
                return canvas
            self.drag(self.store(pair),(self.left-4,380),(1916,382),resize)
        self.restore(show_editor=not browser)
        self.final = self.browser(1920) if browser else screenshot(self.editor.page)

    def enter(self, automatic):
        try:
            fits = self.prepare()
        except Exception:
            self.restore()
            raise
        if not fits:
            self.restore()
            if automatic:
                return False
            raise ValueError("The code or browser does not fit. Adjust ratio or use a single window.")
        self.rec._pair = self
        with self.editor.scene("layout", hold=.25):
            self.mouse = self.editor.layout_pointer()
            self.arrange()
        return True

    def leave(self, destination):
        if destination not in (self.editor_name,self.browser_name):
            raise ValueError("Expand one of the paired windows")
        with self.editor.scene("layout", hold=.15):
            self.expand(destination == self.browser_name)
        rec = self.rec
        rec._pair = None
        rec._activate_window(destination, create=False)
        shot = rec.writer.shots[-1]
        shot.update(rec._window_metadata(destination))
        shot.update(surface="browser" if destination==self.browser_name else "editor",
                    expanded_from=list(rec._windows).index(self.editor_name))

    def observe_save(self, selector, timeout):
        deadline = monotonic() + timeout/1000
        while True:
            start = monotonic()
            ready = selector is not None and selector.is_visible()
            frame = self.editor.snap()
            self.cap.hold(frame, max(1/self.cap.fps, monotonic()-start))
            if ready or (selector is None and monotonic() >= deadline):
                return
            if monotonic() >= deadline:
                self.guard.reject("Saved code did not produce the expected visible result")
