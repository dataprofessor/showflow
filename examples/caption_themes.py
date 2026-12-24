"""Compare themes without exporting six videos. Use the recorded chart refresh as evidence."""
from pathlib import Path
from showflow import Caption

source = Path(__file__).resolve().parents[1] / "docs/media/streamlit.mp4"
captions = Caption(enabled=True, theme="dataprofessor")
captions.compare(
    source, at=10.7, output="themes.png", step=3, total=3,
    heading="Check the updated chart", text="Hover over a blue bar to see its value.",
    themes=["classic", "dataprofessor", "minimal", "light", "cinematic", "developer"],
)
captions.apply(
    source, "chart.mp4",
    [
        {"heading": "Edit the chart", "text": "Set the bar color in VS Code."},
        {"heading": "Watch the rerun", "text": "The chart dims briefly."},
        {"heading": "Inspect the bars", "text": "Hover to read a value."},
    ],
    timing="auto", evidence={"starts": [0, 5.8, 9.1]}, subtitles=["srt", "vtt"],
)
