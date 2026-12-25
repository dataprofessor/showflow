"""Standalone Bash surface for a verified Streamlit lesson on Linux."""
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

    def __init__(self, folder, child, scale, theme):
        self._density = scale
        self.shell = Studio(None, folder, 30, environment=theme)
        self.shell.env = dict(child)

    def __enter__(self):
        try:
            self.shell.standalone("bash", lesson_folder=self.shell.root)
        except BaseException:
            self.shell.stack.close()
            raise
        return self

    def __exit__(self, *args):
        self.shell.stack.close()

    def snapshot(self, cap):
        # Crop the actual VTE window on its private display. The scene renderer
        # supplies the desktop background and shadow for both windows.
        frame = subprocess.check_output([
            "ffmpeg", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "0",
            "-video_size", "3748x1824", "-i", self.shell.display + "+174,118",
            "-frames:v", "1", "-vf", f"scale={1920*cap.scale}:{1080*cap.scale}",
            "-c:v", "mjpeg", "-q:v", "2", "-threads", "1", "-f", "image2pipe", "-"
        ], env=self.shell.env, timeout=10)
        return cap.add(frame)

    def show(self, cap, step, workspace):
        start = cap.key_start = cap.elapsed
        cap.keystrokes = []
        cap.hold(self.snapshot(cap), .65)
        if step.get("launch"):
            if workspace.launched:
                raise ValueError("Already launched")
            verify_saved(*workspace.verified)
            command = "streamlit run " + workspace.app_file
            for key, delay in zip(command, cadence(command, 135, 17)):
                keysound.mark(cap, key)
                self.shell._send(key.encode())
                cap.hold(self.snapshot(cap), delay)
            transcript = self.shell.transcript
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
        return dict(action="show", geometry=dict(action="show", role="terminal", box=[0, .05, .75, .33], event=settled),
                    video_start=start, video_end=cap.elapsed, settled=settled,
                    zoom=1, zoom_frames=0, cursor_frames=0, scroll_frames=0,
                    fallback=False, terminal_mode="standalone")
