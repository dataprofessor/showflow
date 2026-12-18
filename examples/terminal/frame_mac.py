"""Frame a single-window recording on a local wallpaper using FFmpeg."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter


def frame(source, background, output, *, trim=0, radius=16):
    info = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "json", str(source),
    ])
    video = json.loads(info)["streams"][0]
    w, h = video["width"], video["height"]
    x, y = 2 * round(w * .025), 2 * round(h * .035)
    size = (w + 2*x, h + 2*y)
    # Round only the window corners. The shadow falls slightly below the window.
    mask = Image.new("L", (w*4, h*4))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w*4-1, h*4-1), radius*4, fill=255)
    mask = mask.resize((w, h), Image.Resampling.LANCZOS)
    shadow = Image.new("L", size)
    shadow.paste(mask, (x, y + round(y*.22)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(y*.42)).point(lambda p: p*.65)
    with tempfile.TemporaryDirectory() as tmp:
        alpha, shade = Path(tmp)/"mask.png", Path(tmp)/"shadow.png"
        mask.save(alpha)
        layer = Image.new("RGBA", size)
        layer.putalpha(shadow)
        layer.save(shade)
        filters = (
            f"[1:v]scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,"
            f"crop={size[0]}:{size[1]},setsar=1[wall];"
            "[wall][3:v]overlay,loop=loop=-1:size=1:start=0,setpts=N/(30*TB)[desktop];"
            "[0:v]setpts=1.1*(PTS-STARTPTS),fps=30,tpad=stop_mode=clone:stop_duration=2[video];"
            "[video][2:v]alphamerge[window];"
            f"[desktop][window]overlay={x}:{y}:shortest=1"
        )
        subprocess.run([
            "ffmpeg", "-v", "error", "-n", "-ss", str(trim), "-i", str(source),
            "-framerate", "30", "-i", str(background), "-i", str(alpha), "-i", str(shade),
            "-filter_complex", filters, "-c:v", "libx264", "-crf", "12",
            "-movflags", "+faststart", str(output),
        ], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--background", required=True, type=Path)
    parser.add_argument("--trim", type=float, default=0)
    parser.add_argument("--radius", type=int, default=16)
    args = parser.parse_args()
    frame(**vars(args))
