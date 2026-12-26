"""Run the documented first capture and voiceover against an installed distribution."""
import json
import subprocess
import sys
import tempfile
import tomllib
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify_movie(path, *, spoken):
    data = subprocess.check_output([
        "ffprobe", "-v", "error", "-of", "json", "-show_entries",
        "stream=codec_type,width,height,r_frame_rate,duration", str(path),
    ])
    streams = json.loads(data)["streams"]
    video, = [s for s in streams if s["codec_type"] == "video"]
    if (video["width"], video["height"], video["r_frame_rate"]) != (1920, 1080, "30/1"):
        raise ValueError(f"Unexpected video format for {path.name}")
    audio = [s for s in streams if s["codec_type"] == "audio"]
    if bool(audio) != spoken or any(float(s["duration"]) <= 0 for s in streams):
        raise ValueError(f"Check duration and audio tracks for {path.name}")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"], check=True)
    print(f"{path.name} passed ({float(video['duration']):.1f}s)")


def main():
    expected = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if version("showflow") != expected:
        raise SystemExit(f"Install showflow=={expected} in a clean virtual environment first.")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        subprocess.run([sys.executable, "-I", str(ROOT / "examples/quickstart.py")], cwd=folder, check=True)
        if not (folder / "tutorial.project/project.json").is_file():
            raise ValueError("Missing editable project")
        verify_movie(folder / "tutorial.mp4", spoken=False)
        subprocess.run([sys.executable, "-I", "-c",
                        'from showflow import Project\n'
                        'Project.load("tutorial").export("spoken.mp4", narration=True, pacing="adaptive")'],
                       cwd=folder, check=True)
        verify_movie(folder / "spoken.mp4", spoken=True)


if __name__ == "__main__":
    main()
