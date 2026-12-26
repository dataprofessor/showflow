"""Run from the checkout after preparing .lesson-env as in docs/features/desktop.md."""
from pathlib import Path
import json

from showflow import Agent, Teaching


def main():
    objective = "Build a CSV bar chart in Streamlit with VS Code"
    lesson = Teaching.workshop(objective=objective, duration="100s", grounding="strict")
    agent = Agent(teaching=lesson, env=Path(".lesson-env").resolve(),
                  narration=True, resolution="1080p", fps=60)
    result = agent.record(objective, output="daily-visits.mp4", quality="fast")
    Path("teaching-review.json").write_text(json.dumps(result["teaching"], indent=2))


if __name__ == "__main__":
    main()
