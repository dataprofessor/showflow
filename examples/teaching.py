"""Install showflow[words] and run showflow download before recording."""
import json
from pathlib import Path

from showflow import Browser, Recorder, Teaching


def main():
    lesson = Teaching(approach="problem-solving", audience="beginner")
    with Recorder(
        "seasons",
        resolution="1080p",
        fps=60,
        browser=Browser(name="none", theme="dark", zoom=1.6),
        teaching=lesson,
        camera="instructor",
        capture_speed="fast",
        narration=True,
        word_timing=True,
        breathing_room=.45,
        quality_check=True,
    ) as rec:
        rec.page.goto("https://docs.python.org/3/library/functions.html#enumerate")
        example = rec.page.locator("#enumerate + dd pre").first
        example.wait_for(timeout=6000)
        # Set the recording zoom before positioning the section heading.
        rec.page.evaluate("document.documentElement.style.zoom='1.6'")
        rec.page.locator("#enumerate").evaluate("e=>e.scrollIntoView({block:'start'})")
        rec.show(
            example,
            stage=("context", "problem"),
            narration=(
                "Imagine you want to number the seasons. Spring should be number one, "
                "summer number two, and so on."
            ),
        )
        rec.highlight(
            "seasons", target=example, stage="why",
            narration=(
                "A loop over this list gives you each name. "
                "You could keep a separate counter, but then you have to update it on every pass."
            ),
        )
        rec.highlight(
            "enumerate", target=example, stage=("solution", "demonstration"),
            narration=(
                "Python can handle that for you. Wrap the list in enumerate, "
                "and each step gives you a pair. The count comes first, then the name."
            ),
        )
        rec.highlight(
            "start=0", target="#enumerate", cue="zero", stage="refinement",
            narration=(
                "Notice the first pair. The count begins at zero, "
                "so spring gets the wrong number for our list."
            ),
        )
        rec.highlight(
            "start=1", target=example, cue="start", stage="refinement",
            narration="To fix it, set start to one.",
        )
        rec.highlight(
            "(1, 'Spring')", target=example, cue="spring", stage="result",
            narration=(
                "Now spring is number one, summer is number two, "
                "and the loop takes care of the counting."
            ),
        )

    stats = rec.export("seasons.mp4", quality="fast", word_captions=True)
    for name in ("words", "teaching"):
        Path(f"seasons.{name}.json").write_text(json.dumps(stats[name], indent=2))
    print(stats["teaching"]["issues"], stats["qa_flags"])


if __name__ == "__main__":
    main()
