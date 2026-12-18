"""Type in a focused X11 terminal and wait for Bash to report each exit status."""
import time

from Xlib import X, XK
from Xlib.ext import xtest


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
