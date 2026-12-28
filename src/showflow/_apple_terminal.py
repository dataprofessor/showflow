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
    if Path("streamlit.json").exists():
        import json
        os.environ.update(json.loads(Path("streamlit.json").read_text()))
    os.chdir(Path("cwd").read_text())
    print(f"\033]0;{Path(folder).name}\007", end="", flush=True)
    print("\033[2J\033[H\033[3J", end="", flush=True)
    pid, master = pty.fork()
    if pid == 0:
        os.execv("/bin/zsh", ["zsh", "-di"])
    size = fcntl.ioctl(1, termios.TIOCGWINSZ, bytes(8))
    fcntl.ioctl(master, termios.TIOCSWINSZ, size)
    with open(folder + "/input", "rb", buffering=0) as keys, open(folder + "/log", "ab", buffering=0) as log:
        while True:
            ready, _, _ = select.select([keys, master], [], [], 300)
            if not ready:
                break
            if keys in ready:
                data = keys.read(4096)
                if not data:
                    break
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
def _session(studio, *, folder_path=None):
    from .studio import wait_for
    from .backends import apple_tools
    import platform
    if sys.platform == "darwin" and (int(platform.mac_ver()[0].split(".")[0] or 0) < 15 or not apple_tools()):
        raise RuntimeError("Apple Terminal needs macOS 15+ and Xcode Command Line Tools. Run showflow capabilities.")
    with tempfile.TemporaryDirectory(prefix="showflow-") as tmp:
        folder = Path(tmp)
        title = folder.name
        studio.transcript = folder / "log"
        studio.transcript.touch()
        (folder / "path").write_text(studio.env.get("PATH", os.environ["PATH"]))
        (folder / "cwd").write_text(str(folder_path or Path.cwd()))
        if folder_path is not None:
            import json
            settings = {k: v for k, v in studio.env.items() if k.startswith("STREAMLIT_")}
            (folder / "streamlit.json").write_text(json.dumps(settings))
        (folder / ".zshrc").write_text(r"""
unsetopt PROMPT_SP
PROMPT='%F{cyan}%1~%f %# '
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
            yield title


@contextmanager
def _swift(title, output, fps, env, *options):
    swift = Path(__file__).with_name("terminal.swift")
    with subprocess.Popen(["xcrun", "swift", str(swift), title, str(output), str(fps), *options],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0, env=env) as proc:
        try:
            if not select.select([proc.stdout], [], [], 90)[0] or proc.stdout.readline() != b"ready\n":
                raise RuntimeError("Check macOS 15+, Xcode tools and Screen Recording access for the launching app.")
            yield proc
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=25)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
    if proc.returncode:
        raise RuntimeError("ScreenCaptureKit capture failed")


@contextmanager
def capture(studio):
    studio.video = studio.root / "desktop.mp4"
    with _session(studio) as title, _swift(title, studio.video, studio.fps, studio.env):
        time.sleep(.7)
        yield
        time.sleep(.5)
    if not studio.video.is_file():
        raise RuntimeError("ScreenCaptureKit could not finalize the movie")


@contextmanager
def named_terminal(folder, child, scale):
    from .credentials import child_env
    from .terminal_lesson import TerminalLesson
    lesson = TerminalLesson(folder, child, scale, "macos", shell="zsh")
    with _session(lesson.shell, folder_path=folder) as title:
        # Use the normal toolchain environment for xcrun. Only the shell uses
        # the disposable workspace and the selected Python environment.
        with _swift(title, "--frames", 30, child_env()) as proc:
            lesson.frames = proc
            yield lesson


def fit_frame(data, scale):
    """Preserve the actual Terminal aspect ratio and letterbox unused pixels."""
    from io import BytesIO
    from PIL import Image, ImageOps
    with Image.open(BytesIO(data)) as frame:
        if frame.format == "JPEG" and frame.mode == "RGB" and frame.size == (1920*scale, 1080*scale):
            return data
        fitted = ImageOps.pad(frame.convert("RGB"), (1920*scale, 1080*scale), color="#151515")
        out = BytesIO()
        fitted.save(out, "JPEG", quality=97, subsampling=0)
        return out.getvalue()


if __name__ == "__main__":
    bridge(*sys.argv[1:])
