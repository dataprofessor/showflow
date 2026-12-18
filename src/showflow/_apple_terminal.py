"""Capture a dedicated Terminal.app window on macOS 15 or later."""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import shlex
import subprocess
import sys
import tempfile
import time


def bridge(folder):
    """Relay only this recorder's keystrokes to an interactive PTY inside Terminal."""
    import pty
    import termios
    import fcntl

    os.chdir(folder)
    os.environ.update(ZDOTDIR=folder, HISTFILE="/dev/null", HOME=folder)
    os.environ["PATH"] = Path("path").read_text()
    os.chdir(Path("cwd").read_text())
    print(f"\033]0;{Path(folder).name}\007", end="", flush=True)
    print("\033[2J\033[H\033[3J", end="", flush=True)
    pid, master = pty.fork()
    if pid == 0:
        os.execv("/bin/zsh", ["zsh", "-di"])
    size = fcntl.ioctl(1, termios.TIOCGWINSZ, bytes(8))
    fcntl.ioctl(master, termios.TIOCSWINSZ, size)
    started = False
    with open(folder + "/input", "rb", buffering=0) as keys, open(folder + "/log", "ab", buffering=0) as log:
        while True:
            ready, _, _ = select.select([keys, master], [], [], 300)
            if not ready:
                break
            if keys in ready:
                data = keys.read(4096)
                if not data:
                    break
                if not started:
                    print(f"\033]7;{Path.cwd().as_uri()}\007\033]0;–zsh\007", end="", flush=True)
                    started = True
                os.write(master, data)
            if master in ready:
                data = os.read(master, 65536)
                if not data:
                    break
                log.write(data)
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()
    os.close(master)


@contextmanager
def capture(studio):
    from .studio import wait_for
    with tempfile.TemporaryDirectory(prefix="showflow-") as tmp:
        folder = Path(tmp)
        title = folder.name
        studio.transcript = folder / "log"
        studio.transcript.touch()
        (folder / "activate-demo").write_text("source " + shlex.quote(os.environ["VIRTUAL_ENV"] + "/bin/activate"))
        (folder / "path").write_text(os.environ["PATH"])
        (folder / "cwd").write_text(str(Path.cwd()))
        (folder / ".zshrc").write_text(r"""
unsetopt PROMPT_SP
source "$ZDOTDIR/activate-demo"
setopt PROMPT_SUBST
PROMPT="(${VIRTUAL_ENV:t}) %n@${HOST%%-*} %1~ %# "
preexec() { printf '\033]133;C\007' }
precmd() { printf '\033]133;D;%s\007' "$?" }
""")
        os.mkfifo(folder / "input", 0o600)
        launcher = folder / "Showflow.command"
        args = [sys.executable, "-I", str(Path(__file__).resolve()), tmp]
        launcher.write_text("#!/bin/zsh -f\n" + "exec " + shlex.join(args) + "\n")
        launcher.chmod(0o700)
        with open(folder / "input", "r+b", buffering=0) as pipe:
            studio.window = studio.mac_input = pipe
            subprocess.run(["open", "-a", "Terminal", str(launcher)], check=True)
            wait_for(lambda: b"\x1b]133;D;" in studio.transcript.read_bytes(), "Terminal prompt", 20)
            time.sleep(.8)
            studio.video = studio.root / "desktop.mp4"
            swift = Path(__file__).with_name("terminal.swift")
            with subprocess.Popen(["xcrun", "swift", str(swift), title, str(studio.video), str(studio.fps)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=studio.env) as proc:
                try:
                    if not select.select([proc.stdout], [], [], 90)[0] or proc.stdout.readline() != b"ready\n":
                        raise RuntimeError("ScreenCaptureKit failed to start. Check Terminal and Screen Recording access.")
                    pipe.write(b"\x0c")
                    time.sleep(1.65)
                    yield
                    time.sleep(.5)
                finally:
                    proc.stdin.close()
                    try:
                        proc.wait(timeout=25)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        raise
            if proc.returncode or not studio.video.is_file():
                raise RuntimeError("ScreenCaptureKit could not finalize the movie")


if __name__ == "__main__":
    bridge(*sys.argv[1:])
