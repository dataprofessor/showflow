"""Run the Ubuntu GNOME Terminal example on an isolated X11 display."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageOps
from Xlib import Xatom, display

from bash_session import bash_commands


@contextmanager
def terminal(*, background):
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=home + "/.config",
                       XDG_RUNTIME_DIR=home, XDG_SESSION_TYPE="x11", GDK_BACKEND="x11",
                       GTK_THEME="Yaru", LIBGL_ALWAYS_SOFTWARE="1")
            env.pop("WAYLAND_DISPLAY", None)
            proc = subprocess.run([
                "xvfb-run", "-a", "-s", "-screen 0 1280x720x24", "dbus-run-session", "--",
                sys.executable, sys.argv[0], "--private-display",
            ], env=env)
        raise SystemExit(proc.returncode)
    if sys.argv[1:] != ["--private-display"]:
        raise SystemExit("Run python examples/terminal/ubuntu.py")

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
    for key, value in (("gtk-theme", "Yaru"), ("icon-theme", "Yaru"),
                       ("font-name", "Ubuntu 12"), ("monospace-font-name", "Ubuntu Mono 19")):
        subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", key, value], check=True)
    subprocess.run(["gsettings", "set", "org.gnome.desktop.wm.preferences",
                    "button-layout", ":minimize,maximize,close"], check=True)
    wm = subprocess.Popen(["mutter", "--x11", "--replace"])
    try:
        time.sleep(2)
        if wm.poll() is not None:
            raise RuntimeError("Mutter failed to start")
        status = Path.home() / "status"
        app = subprocess.Popen([
            "gnome-terminal", "--wait", "--geometry=82x19", "--hide-menubar",
            "--working-directory=" + str(Path(__file__).resolve().parent),
            "--", "env", "HISTFILE=/dev/null", r"PS1=\[\e[1;32m\]\W\[\e[0m\] \$ ",
            'PROMPT_COMMAND=echo $? >> "$HOME/status"', "bash", "--noprofile", "--norc",
        ])
        try:
            yield bash_commands(screen, status)
        finally:
            app.terminate()
            app.wait(timeout=5)
    finally:
        screen.close()
        wm.terminate()
        wm.wait(timeout=5)
