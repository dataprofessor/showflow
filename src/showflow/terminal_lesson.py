"""Standalone Bash surface for a verified Streamlit lesson on Linux."""
import os
from pathlib import Path
import select
import socket
import subprocess
import time
from urllib.parse import urlsplit

from . import keysound
from .gestures import cadence
from .presenter import verify_saved
from .studio import Studio, wait_for


class TerminalLesson:
    _native = True
    _standalone = True
    # Logical X11 pixels. The private GTK display renders at double density.
    crop = (88, 14, 1872, 1053)

    @classmethod
    def pointer_position(cls, x, y):
        left, top, width, height = cls.crop
        return left + x * width / 1920, top + y * height / 1080

    def __init__(self, folder, child, scale, theme, *, shell="bash"):
        self.program = shell
        self._density = scale
        self.shell = Studio(None, folder, 30, environment=theme)
        self.shell.env = dict(child)

    def __enter__(self):
        try:
            self.shell.standalone(self.program, lesson_folder=self.shell.root, crop=self.crop)
            self.frames = subprocess.Popen(
                ["/usr/bin/python3", "-I", Path(__file__).with_name("_terminal_frames.py"), str(self._density), *map(str, self.crop)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=self.shell.env, bufsize=0)
            self.shell.stack.callback(self.close_frames)
        except BaseException:
            self.shell.stack.close()
            raise
        return self

    def __exit__(self, *args):
        self.shell.stack.close()

    def close_frames(self):
        self.frames.stdin.close()
        self.frames.stdout.close()
        try:
            self.frames.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.frames.kill()
            self.frames.wait()

    def snapshot(self, cap, *, changed=False):
        # Capture only on demand so idle reading time consumes no encoder cycles.
        deadline = time.monotonic() + 10
        stream = self.frames.stdout
        def read(count):
            data = bytearray()
            while len(data) < count:
                if not select.select([stream], [], [], max(0, deadline-time.monotonic()))[0]:
                    raise TimeoutError("Terminal capture timed out")
                chunk = os.read(stream.fileno(), count-len(data))
                if not chunk:
                    raise RuntimeError("Terminal capture stopped unexpectedly")
                data.extend(chunk)
            return bytes(data)
        while True:
            self.frames.stdin.write(b"F\n" if hasattr(self.shell, "mac_input") else b"F")
            size = int.from_bytes(read(4), "big")
            if not 0 < size <= 32*1024*1024:
                raise RuntimeError("Invalid terminal frame")
            data = read(size)
            if not changed or data != self.previous:
                self.previous = data
                if hasattr(self.shell, "mac_input"):
                    from ._apple_terminal import fit_frame
                    data = fit_frame(data, self._density)
                return cap.add(data)
            if time.monotonic() >= deadline:
                raise TimeoutError("Terminal echoed input without a visible update")

    def show(self, cap, step, workspace):
        start = cap.key_start = cap.elapsed
        cap.keystrokes = []
        cap.hold(self.snapshot(cap), .65)
        if step.get("launch"):
            if workspace.launched:
                raise ValueError("Already launched")
            verify_saved(*workspace.verified)
            command = "streamlit run " + workspace.app_file
            transcript = self.shell.transcript
            for n, (key, delay) in enumerate(zip(command, cadence(command, 135, 17)), 1):
                keysound.mark(cap, key)
                self.shell._send(key.encode())
                deadline = time.monotonic() + 3
                while command[:n].encode() not in transcript.read_bytes():
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Terminal echo")
                    time.sleep(.004)
                # VTE paints at the next display refresh after the shell echoes.
                time.sleep(.022)
                cap.hold(self.snapshot(cap, changed=True), delay)
            wait_for(lambda: command.encode() in transcript.read_bytes(), "Visible launch command", 5)
            cap.hold(self.snapshot(cap), .35)
            keysound.mark(cap, "Enter")
            self.shell._send(b"\r")
            wait_for(lambda: workspace.app.encode() in transcript.read_bytes(), "Streamlit URL", 20)
            with socket.create_connection(("127.0.0.1", urlsplit(workspace.app).port), 3):
                workspace.launched = True
            time.sleep(.25)
        settled = cap.elapsed - start
        cap.hold(self.snapshot(cap), max(2., step.get("hold", 0)))
        cap.chapters.append((start, cap.elapsed, step.get("caption", "") if cap.captions else ""))
        return dict(action="show", geometry=dict(action="show", role="terminal", box=[0, .05, .75, .33], event=settled, settled_at=settled),
                    video_start=start, video_end=cap.elapsed, settled=settled,
                    zoom=1, zoom_frames=0, cursor_frames=0, scroll_frames=0,
                    fallback=False, terminal_mode="standalone")
