"""Record real Bash commands in Xfce Terminal on a private Linux desktop."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageOps
from Xlib import X, Xatom, XK, display
from Xlib.ext import xtest


@contextmanager
def terminal(*, background):
    if len(sys.argv) == 1:
        # Xfconf is activated by D-Bus, so isolate its settings before starting the bus.
        with tempfile.TemporaryDirectory() as config:
            proc = subprocess.run([
                "xvfb-run", "-a", "-s", "-screen 0 1280x720x24", "dbus-run-session", "--",
                sys.executable, sys.argv[0], "--private-display",
            ], env=dict(os.environ, XDG_CONFIG_HOME=config))
        raise SystemExit(proc.returncode)
    if sys.argv[1:] != ["--private-display"]:
        raise SystemExit("Run python examples/terminal/cli.py")
    with tempfile.TemporaryDirectory() as folder:
        status = Path(folder) / "status"
        # Apply a little padding to this session's terminal only.
        theme = Path(folder) / "gtk-3.0"
        theme.mkdir()
        (theme / "gtk.css").write_text("vte-terminal { padding: 14px 20px; }")
        env = dict(os.environ, HOME=folder, XDG_CONFIG_HOME=folder, GTK_THEME="Adwaita:dark",
                   HISTFILE="/dev/null", PS1=r"\[\e[1;36m\]\W\[\e[0m\] \$ ",
                   PROMPT_COMMAND='echo $? >> "$HOME/status"')
        screen = display.Display()
        root = screen.screen().root
        with Image.open(background) as image:
            wallpaper = ImageOps.fit(image.convert("RGB"), (1280, 720))
        pixmap = root.create_pixmap(1280, 720, 24)
        pixmap.put_pil_image(pixmap.create_gc(), 0, 0, wallpaper)
        root.change_attributes(background_pixmap=pixmap)
        root.change_property(screen.intern_atom("_XROOTPMAP_ID"), Xatom.PIXMAP, 32, [pixmap.id])
        root.clear_area()
        root.warp_pointer(1240, 665)
        screen.sync()
        for key, value in (("theme", "Default-hdpi"), ("title_font", "Sans Bold 11")):
            subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/" + key,
                            "-n", "-t", "string", "-s", value], env=env, check=True)
        wm = subprocess.Popen(["xfwm4", "--compositor=on"], env=env)
        try:
            time.sleep(.8)
            app = subprocess.Popen([
                "xfce4-terminal", "--disable-server", "--geometry=74x17+96+62", "--show-menubar",
                "--hide-scrollbar", "--font=DejaVu Sans Mono 18",
                "--color-bg=#121923", "--color-text=#edf4ff", "--title=Bash",
                "--execute", "bash", "--noprofile", "--norc",
            ], cwd=Path(__file__).resolve().parent, env=env)
            try:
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

                yield run
            finally:
                app.terminate()
                app.wait(timeout=5)
        finally:
            screen.close()
            wm.terminate()
            wm.wait(timeout=5)
