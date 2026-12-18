"""Convert one Showflow MP4 into a looping GIF beside the input."""
import argparse
from pathlib import Path
import subprocess


def to_gif(source: Path, *, terminal=False, hold=0):
    output = source.with_suffix(".gif")
    # Focus on the VS Code terminal in the 2040 x 976 demo recording.
    crop = "crop=960:330:108:566," if terminal else ""
    tail = f"tpad=stop_mode=clone:stop_duration={hold}," if hold else ""
    filters = (
        f"{tail}fps=15,{crop}scale=960:-2:flags=lanczos,split[a][b];"
        "[a]palettegen=stats_mode=diff[p];"
        "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-i", str(source),
        "-filter_complex", filters, "-loop", "0", str(output),
    ], check=True)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--terminal", action="store_true", help="Crop to the VS Code demo terminal")
    parser.add_argument("--hold", type=float, default=0, help="Hold the final frame for extra seconds")
    args = parser.parse_args()
    print(to_gif(args.source, terminal=args.terminal, hold=args.hold))
