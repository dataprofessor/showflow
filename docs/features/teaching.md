# Plan and review a lesson

Use `Teaching` when a browser walkthrough should explain a task from start to finish. Python supplies an outline, adds reading time and checks the finished sequence. You supply the explanation and real actions. There is no LLM requirement.

## Start with the viewer's problem

Suppose you want to number the seasons from one. A loop supplies the names, but keeping a counter by hand adds another step. Show why that matters before introducing `enumerate`.

This example uses captions and the [actual Python reference](https://docs.python.org/3/library/functions.html#enumerate). It needs the normal browser setup and no speech model.

```python
from showflow import Recorder, Teaching

lesson = Teaching(approach="problem-solving", audience="beginner")
for item in lesson.outline():
    print(item["stage"], item["prompt"])

with Recorder("seasons", teaching=lesson, resolution="1080p", captions=True) as rec:
    rec.open("https://docs.python.org/3/library/functions.html#enumerate",
             ready_selector="#enumerate", stage=("context", "problem"),
             caption="How can we number the seasons starting with one?")
    example = rec.page.locator("#enumerate + dd pre").first
    rec.highlight("seasons", target=example, stage="why",
                  caption="A loop gives us each name. Counting by hand adds work.")
    rec.highlight("enumerate", target=example, stage=("solution", "demonstration"),
                  caption="Each pair contains a count and a season.")
    rec.highlight("start=1", target=example, stage="refinement",
                  caption="The count starts at zero unless we set start to one.")
    rec.highlight("(1, 'Spring')", target=example, stage="result",
                  caption="Spring is now first, followed by summer.")

report = rec.export("seasons.mp4")["teaching"]
print(report["needs_review"], report["issues"])
```

For the narrated version, install `showflow[words]`, run `showflow download` and then run [`python examples/teaching.py`](https://github.com/dataprofessor/showflow/blob/master/examples/teaching.py) from the repository root. It saves the MP4, word timings and teaching review. Use a new folder or project name if `seasons.project` already exists.

## Choose an approach

| Approach | Main stages |
| --- | --- |
| `problem-solving` | `problem`, `solution`, `demonstration` |
| `step-by-step` | `prerequisites`, `step` |
| `concept-first` | `concept`, `example` |
| `before-and-after` | `before`, `change`, `after` |
| `troubleshooting` | `symptom`, `diagnosis`, `fix` |
| `quick-tip` | `tip`, `demonstration` |
| `learn-by-building` | `prerequisites`, `build`, `run` |
| `worked-example` | `problem`, `solution`, `walkthrough`, `practice` |
| `mistake-first` | `mistake`, `consequence`, `correction` |
| `comparison` | `option-a`, `option-b`, `trade-offs`, `recommendation` |
| `prediction` | `question`, `prediction`, `reveal`, `explanation` |
| `progressive-disclosure` | `simple`, `extend`, `complete` |
| `code-along` | `explanation`, `type`, `follow-along`, `run` |
| `challenge` | `challenge`, `hint`, `prediction`, `solution` |

Every outline also includes `context`, `why` and `result` by default. For a shorter lesson, omit individual requirements with `context=False`, `explain_why=False` or `verify_result=False`. Use `refinement` for optional changes. Repeat a stage across actions or combine roles in a tuple. Check `lesson.outline()` for the expected order.

Choose `beginner`, `intermediate` or `advanced` for the audience. Showflow defaults to instructor movement and adaptive pacing with teaching enabled. It gives beginners more caption reading time and reserves at least 1.5 seconds for automatic result holds. Intermediate and advanced result minima are 1 and 0.65 seconds. Manual holds override these capture budgets. The review can still flag short scenes.

## Check the final edit

The same report is available in `rec.report()["teaching"]` after export and the MP4's `.export.json`. Each observation includes the output scene number, original source scene, labels and evidence type. The report omits lesson text. If you reorder or disable scenes, re-export to check the new order.

- Missing or out-of-order stages point to gaps in the lesson. An untagged action needs a stage.
- Unexplained scenes lack both visible caption text and exported speech. Writing a narration script without enabling audio does not count.
- Rushed captions and short results need more viewing time.
- A result label alone cannot verify an outcome. Select the output with `highlight` or call `rec.expect_text("Exact visible text")` immediately after the result action. A failed assertion stops capture. Review warnings leave the video available.

Checks use labels, timing and observed browser evidence. Review the actual video for accuracy and readability. A successful selection does not establish that the selected content is the correct answer.

For speech use [narration and word timing](narration.md). With `Agent(teaching=lesson, planner=...)`, the outline is available in the plan and a custom planner can label recorded actions. A generic tour cannot infer a teaching narrative from headings. The built-in desktop teaching recipe covers the Streamlit CSV bar chart.

## Learn by building a Streamlit app

Prepare the [Linux desktop and verified CSV environment](desktop.md) through the `showflow verify` step. For local speech, install `python -m pip install 'showflow[words]'` and run `showflow download`. From the checkout, run `python examples/learn_by_building.py` or use this code.

```python
from pathlib import Path
from showflow import Agent, Teaching

goal = "Build a CSV bar chart in Streamlit with VS Code"
lesson = Teaching.workshop(objective=goal, duration="100s", grounding="strict")
agent = Agent(teaching=lesson, env=Path(".lesson-env").resolve(),
              narration=True, resolution="1080p", fps=60)
stats = agent.record(goal, output="daily-visits.mp4", quality="fast")
print(stats["teaching"]["recommendations"])
```

The built-in recipe uses the bundled practice CSV and a starter file. It records three edits in desktop VS Code, checks saved source, launches Streamlit from the integrated terminal and checks five marks and the Thursday tooltip in Chromium. The opening and closing views reuse captured app frames. The desktop background and window overview are presentation effects. Set `narration=False` for a captioned version. Word highlighting and linked selections require local Kokoro. Export from the recording session to preserve those timings.

## Plan for a specific audience

`Teaching(objective="Build a Streamlit chart", duration="2m")` chooses an outline using keywords. Supply an explicit approach to override the choice. Duration is a planning target. The review flags deviations over 15% without cutting speech or actions. Use `Teaching.beginner()`, `Teaching.quick_tip()`, `Teaching.code_along_lesson()`, `Teaching.troubleshooting()`, `Teaching.workshop()` or `Teaching.dataprofessor(objective=goal)` as starting points.

Inspect `lesson.behavior()` for narration guidance, typing speed and zoom. With `rec.highlight("read_csv", target=code, focus=True)` a beginner sees the named token, an intermediate viewer sees the call and an advanced viewer sees its statement. Use a locator containing parseable Python. Exact text remains the fallback. Prediction and follow-along stages leave time after speech. Manual holds take priority. Automatic extensions may hold the last captured frame. Set `adaptive_pauses=False` to omit these additional holds.

For multiple selections in a single utterance use a Recorder with `narration=True, word_timing=True`. Pass a locator containing the visible strings. The following call assumes the chart code is visible in a browser.

```python
rec.choreograph(
    "Use Day to label the bars along the bottom, and Visits for height.",
    [("Day", 'x="Day"'), ("Visits", 'y="Visits"')],
    target=code, stage="build",
)
```

Keep linked selections together. If a drag cannot finish before the next cue, lengthen the intervening explanation. Use `rec.export("lesson.mp4", captions=False, word_captions=True)` for active-word captions.

## Check sources and teaching quality

With `grounding="strict"`, call `rec.reference("https://docs.python.org/3/library/functions.html", "enumerate")` before browser actions. Refresh the reference whenever the topic changes. Showflow checks the passage in an isolated browser context. Built-in desktop scenes use the reviewed excerpts stored with the example. Trusted hosts include the Python, Streamlit, pandas and VS Code documentation. Extend them with `official_hosts=("docs.example.org",)`. Verify a result before enabling preview or recap. Strict export rejects missing sources and missing required results.

The seven scores track stage coverage, order, explanations, pacing, verification, cue alignment and source coverage. They measure observable checks. Review accuracy and teaching quality yourself. Call `lesson.assess(stats["teaching"], reviewer=my_reviewer)` for optional separate feedback. Your callable receives the outline and a copy of the report. Showflow makes no automatic AI request.

## Ask for the next teaching step

Call `rec.teaching_hint()` during a capture, or `lesson.next_step(completed, verified=False)` from a planner. The next step uses captured labels and visible verification. Beginner builds include a concept explanation. Beginner and intermediate builds invite a prediction before the result. On a real failure use `failure=True` to guide the viewer through the symptom, diagnosis and fix. Never manufacture an error for the camera. A result without proof still requires verification.

With named VS Code windows, `rec.highlight` selects actual rendered code. Use `rec.choreograph` with spaced spoken cues to select multiple parameters in one utterance. For a complete desktop recording see the [dashboard walkthrough](desktop.md#record-a-five-window-dashboard-tutorial).

## Keep narration with the code

Open on the evidence for the first question. For example, show the notebook table while asking which weekday had the most visits. Bring up the chart reference when you explain its arguments.

In a named VS Code window, give each operation its own narration. With narration enabled, each call below starts speech at the typing action. The next step waits for both the current typing and speech to finish. No manual pause is required.

```python
# Start with an empty app.py beside visits.csv.
rec.open_editor("app.py", window="code")
rec.append_code("import pandas as pd\n", narration="Import pandas to read the table.")
rec.append_code("import streamlit as st\n\n", narration="Import Streamlit for the dashboard.")
rec.append_code('visits = pd.read_csv("visits.csv")\n', narration="Load the visits file.")
rec.save()
```

In 0.1.17, start with the problem and explain why the change helps. For narrated teaching plans with `explain_why=True`, review checks for a spoken `why` stage before the first build, solution, typing, step or fix stage. This checks tags and timing. You still write and verify the explanation.

Try `rec.export("lesson.mp4", narration=True, sync="auto", pacing="adaptive")`. Auto sync starts explanations of typing and selections at the action and waits for settled results on result scenes. It uses the recorded event times and measured audio. Adaptive pacing leaves time to observe results and read captions before advancing. Explicit scene sync and spoken cues take precedence. Keep each explanation with the action it describes.

Use `sync="settled"` to wait for the completed line before explaining its result. A single long narration still plays as one clip. Split it at the points where the viewer needs to see a new action.
