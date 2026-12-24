"""Caption Showflow's actual split-screen Streamlit capture without rerunning the app."""
from pathlib import Path

from showflow import Caption

source = Path(__file__).resolve().parents[1] / "docs/media/streamlit.mp4"
steps = [
    {"start": 0, "caption": {
        "heading": "Change the bar color",
        "text": "Edit the color in `mark_bar` in VS Code.",
    }},
    {"start": 5.8, "caption": {
        "heading": "Watch Streamlit rerun",
        "text": "The chart dims while the app refreshes.",
    }},
    {"start": 9.1, "caption": {
        "heading": "Check the updated chart",
        "text": "Hover over a blue bar to see its value.",
    }},
]

if __name__ == "__main__":
    for style in ("lower-third", "compact"):
        caption = Caption(enabled=True, style=style, rise=True)
        caption.apply(source, f"streamlit-{style}.mp4", steps)
