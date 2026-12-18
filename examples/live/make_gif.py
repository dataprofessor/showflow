import subprocess

filters = (
    "fps=20,scale=1530:732:flags=lanczos,split[a][b];"
    "[a]palettegen=stats_mode=full[p];"
    "[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle"
)
subprocess.run([
    "ffmpeg", "-n", "-i", "docs/media/streamlit.mp4",
    "-filter_complex", filters, "-loop", "0", "streamlit.gif",
], check=True)
