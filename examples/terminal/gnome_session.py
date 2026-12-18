"""Run the Ubuntu GNOME Terminal example on an isolated X11 display."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from bash_session import bash_commands, wallpaper_display


@contextmanager
def terminal(*, background):
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, SHOWFLOW_PRIVATE_HOME=home, HOME=home, XDG_CONFIG_HOME=home + "/.config",
                       XDG_RUNTIME_DIR=home, XDG_SESSION_TYPE="x11", GDK_BACKEND="x11",
                       GTK_THEME="Yaru", LIBGL_ALWAYS_SOFTWARE="1")
            env.pop("WAYLAND_DISPLAY", None)
            proc = subprocess.run([
                "xvfb-run", "-a", "-s", "-screen 0 1280x720x24", "dbus-run-session", "--",
                sys.executable, sys.argv[0], "--private-display",
            ], env=env)
        raise SystemExit(proc.returncode)
    if sys.argv[1:] != ["--private-display"] or os.environ.get("SHOWFLOW_PRIVATE_HOME") != str(Path.home()):
        raise SystemExit("Run python examples/terminal/ubuntu.py")

    theme = Path.home() / ".config/gtk-3.0"
    theme.mkdir(parents=True, exist_ok=True)
    (theme / "gtk.css").write_text("vte-terminal { padding: 12px 16px; }")
    subprocess.run(["gsettings", "set", "org.gnome.mutter", "center-new-windows", "true"], check=True)
    subprocess.run(["gsettings", "set", "org.gnome.Terminal.Legacy.Settings", "headerbar", "true"], check=True)
    for key, value in (("gtk-theme", "Yaru"), ("icon-theme", "Yaru"),
                       ("font-name", "Ubuntu 12"), ("monospace-font-name", "Ubuntu Mono 19")):
        subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", key, value], check=True)
    subprocess.run(["gsettings", "set", "org.gnome.desktop.wm.preferences",
                    "button-layout", ":minimize,maximize,close"], check=True)
    screen = None
    wm = subprocess.Popen(["mutter", "--x11", "--replace"])
    try:
        time.sleep(2)
        if wm.poll() is not None:
            raise RuntimeError("Mutter failed to start")
        screen = wallpaper_display(background, desktop_layer=True)
        status = Path.home() / "status"
        app = subprocess.Popen([
            "gnome-terminal", "--wait", "--geometry=75x16", "--hide-menubar",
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
        if screen is not None:
            screen.close()
        wm.terminate()
        wm.wait(timeout=5)
