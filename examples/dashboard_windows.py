"""Build a dashboard from a blank file using real, named Linux windows."""
from pathlib import Path
import os
import shutil
import tempfile

from showflow import Browser, Recorder, Teaching

DOCS = "https://docs.streamlit.io/1.51.0/develop/api-reference/charts/st.bar_chart"
BARS = ".mark-rect.role-mark path"
APP = "http://127.0.0.1:8501"
STEPS = [
    ("import pandas as pd\n", "Import pandas as P D to work with the table."),
    ("import streamlit as st\n\n", "Import Streamlit as S T to build the dashboard."),
    ('visits = pd.read_csv("visits.csv")\n', "Read the visits C S V file into a table called visits."),
    ('st.title("Daily visits")\n', "Give the dashboard a title, Daily visits."),
    ('st.metric("Total visits", visits["Visits"].sum())\n', "For the total, add up the Visits column and display the sum as a metric."),
]
CHART = [
    ("st.bar_chart(\n", "Call the bar chart function."),
    ('    visits, x="Day", y="Visits",\n', "Pass in the table and map its two columns to the axes."),
    ('    sort=False, color="#3A8EEE"\n)\n', "Keep the weekdays in file order and choose blue for the bars."),
]
SOURCE = "".join(text for text, _ in STEPS + CHART)


def capture(project, notebook_url, env):
    lesson = Teaching(approach="learn-by-building", objective="Build a daily visits dashboard",
                      audience="intermediate", code_along=True)
    with tempfile.TemporaryDirectory() as folder:
        starter = Path(folder) / "app.py"
        starter.touch()
        shutil.copy(Path(__file__).resolve().parents[1] / "src/showflow/examples/csv/visits.csv", folder)
        with Recorder(project, browser=Browser(theme="dark", zoom=1.2),
                      browser_padding="5%", background="tide", resolution="1080p", fps=60,
                      teaching=lesson, narration=True, word_timing=True, typing_speed=148) as rec:
            print("Executed notebook", flush=True)
            rec.open(notebook_url, window="jupyter", ready_selector=".jp-OutputArea-output table",
                     stage="context", narration="Here are five days of website visits. How many visits did we get in total, and which day was busiest?")
            rec.expect_text("242")
            rec.show(rec.page.locator(".jp-OutputArea-output table").first,
                          stage="prerequisites", narration="In Jupyter Lab, pandas has already loaded this file. Each row is one weekday.")
            rec.highlight("242", target=rec.page.locator("td", has_text="242").first,
                          stage="why", narration="Thursday stands out here. Let's build a dashboard so we can spot the peak without scanning every row.")
            print("VS Code", flush=True)
            rec.open_editor(starter, window="code", stage="build",
                            narration="In VS Code, start with a blank Python file beside the same CSV.")
            for text, explanation in STEPS:
                rec.append_code(text, stage="build", narration=explanation)
            print("Official chart reference", flush=True)
            rec.open(DOCS, window="docs", ready_selector="h2:has-text('st.bar_chart')", stage="build",
                     narration="For the daily comparison, Streamlit's bar chart takes a table and the column names for each axis.")
            rec.expect_text("st.bar_chart")
            rec.switch_window("code", stage="build", narration="Add the chart below the total.")
            for text, explanation in CHART:
                rec.append_code(text, stage="build", narration=explanation)
            rec.highlight('x="Day"', stage="build", narration="Day supplies the labels along the bottom.")
            rec.highlight('y="Visits"', stage="follow-along",
                          narration="Visits controls the height of each bar. Check that both names match your file.")
            rec.save(stage="build", narration="Save the file before running it.")
            print("Standalone terminal", flush=True)
            rec.open_terminal(window="terminal", env=env, stage="run",
                              narration="Switch to Bash in the same project folder.")
            rec.run("streamlit run app.py", wait_for_url=APP, stage="run",
                    narration="Run Streamlit with the Python file we just saved.")
            print("App", flush=True)
            rec.open(APP, window="app", ready_selector=BARS+" >> nth=4", stage="prediction",
                     narration="Our total is nine hundred and twenty visits. Which bar do you expect to be tallest?")
            app = rec.page
            origin = app.evaluate("performance.timeOrigin")
            assert app.locator(BARS).count() == 5
            rec.hover(app.locator(BARS).nth(3), stage="result", sync="settled",
                      narration="Thursday had two hundred and forty two visits. That's the value we saw in the notebook.")
            rec.expect_text("242")
            print("Refine the chart", flush=True)
            rec.switch_window("code", stage="refinement",
                              narration="Let's make one change while the server is running.")
            rec.layout("side-by-side", windows=["code", "app"], ratio=.6)
            rec.replace("#3A8EEE", "#16B88D", stage="refinement",
                        narration="Change the chart color from blue to green.")
            rec.save(stage="refinement", ready_selector=BARS+'[fill="#16B88D" i] >> nth=4',
                     narration="Save the file. Watch the bars on the right turn green.")
            rec.expect_text("920")
            rec.layout("single", window="app")
            rec.switch_window("app", ready_selector=BARS+'[fill="#16B88D" i] >> nth=4',
                              stage="recap", narration="The chart is green, and our data is unchanged. We went from a CSV to a total and an interactive chart.")
            assert app is rec.page and origin == app.evaluate("performance.timeOrigin")
            rec.hover(app.locator(BARS).nth(3), stage="next",
                      narration="Try adding a sixth day to the file. How will the total and the chart change?")
            rec.expect_text("242")
        return rec


if __name__ == "__main__":
    recording = capture("dashboard", os.environ["NOTEBOOK_URL"], Path(".lesson-env"))
    recording.export("dashboard.mp4", workers=2, quality="fast", sync="scene",
                     word_captions=True, qa="privacy")
