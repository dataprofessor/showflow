"""Type in a focused X11 terminal and wait for Bash to report each exit status."""
import time

from PIL import Image, ImageOps
from Xlib import X, Xatom, XK, display
from Xlib.ext import xtest


def wallpaper_display(background, *, desktop_layer=False):
    screen = display.Display()
    root = screen.screen().root
    with Image.open(background) as image:
        wallpaper = ImageOps.fit(image.convert("RGB"), (1280, 720))
    pixmap = root.create_pixmap(1280, 720, 24)
    pixmap.put_pil_image(pixmap.create_gc(), 0, 0, wallpaper)
    if desktop_layer:
        # Standalone Mutter paints over the root pixmap. Use X11's desktop layer.
        desktop = root.create_window(0, 0, 1280, 720, 0, 24, background_pixmap=pixmap)
        desktop.change_property(screen.intern_atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM,
                                32, [screen.intern_atom("_NET_WM_WINDOW_TYPE_DESKTOP")])
        desktop.map()
    else:
        root.change_attributes(background_pixmap=pixmap)
        root.change_property(screen.intern_atom("_XROOTPMAP_ID"), Xatom.PIXMAP, 32, [pixmap.id])
        root.clear_area()
    root.warp_pointer(1240, 665)
    screen.sync()
    return screen


def bash_commands(screen, status):
    def wait_for_prompt(number):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if status.exists():
                lines = status.read_text().splitlines()
                if len(lines) >= number:
                    return int(lines[number-1])
            time.sleep(.04)
        raise TimeoutError("Bash did not return to the prompt")

    prompt = 1
    wait_for_prompt(prompt)
    time.sleep(.8)
    focus = screen.get_input_focus().focus

    def run(command):
        nonlocal prompt
        for char in command + "\n":
            if screen.get_input_focus().focus != focus:
                raise RuntimeError("Terminal lost focus")
            shift = screen.keysym_to_keycode(XK.XK_Shift_L)
            key = screen.keysym_to_keycode(XK.XK_Return if char == "\n" else ord(char))
            if char.isupper():
                xtest.fake_input(screen, X.KeyPress, shift)
            xtest.fake_input(screen, X.KeyPress, key)
            xtest.fake_input(screen, X.KeyRelease, key)
            if char.isupper():
                xtest.fake_input(screen, X.KeyRelease, shift)
            screen.sync()
            time.sleep(.15 if char == " " else .085)
        prompt += 1
        result = wait_for_prompt(prompt)
        time.sleep(1.7)
        return result

    return run
