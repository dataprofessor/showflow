"""Record real Bash commands in Xfce Terminal on a private Linux desktop."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from Xlib import X, XK, display
from Xlib.ext import xtest


@contextmanager
def terminal():
    if len(sys.argv) == 1:
        os.execvp("xvfb-run", ["xvfb-run", "-a", "-s", "-screen 0 1152x584x24",
                               "dbus-run-session", "--", sys.executable, sys.argv[0],
                               "--private-display"])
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
        screen.screen().root.warp_pointer(950, 14)
        screen.sync()
        wm = subprocess.Popen(["xfwm4", "--compositor=off"], env=env)
        try:
            time.sleep(.8)
            app = subprocess.Popen([
                "xfce4-terminal", "--disable-server", "--maximize", "--show-menubar",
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
