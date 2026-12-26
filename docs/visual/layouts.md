# Window layouts

**Linux X11 since 0.1.16. Mac and Windows preview in 0.1.17.** [Run the complete example](#record-a-complete-example) or [use a coding agent](#agent-prompt).

Compare the same Streamlit chart at three widths, then choose what to show beside VS Code. Select a screenshot to inspect it at full size.

## Split ratios

`ratio` sets the editor's share of the available width, from `0.4` to `0.6`. The browser takes the rest. These captures keep the code and font size fixed.

<div class="sf-clips">
<article><header>40 / 60 · More chart space</header>
<a href="../media/layouts/app4.webp"><img alt="VS Code at 40 percent beside the daily visits chart" src="../media/layouts/app4.webp"></a></article>
<article><header>50 / 50 · Equal widths <small>Default</small></header>
<a href="../media/layouts/app5.webp"><img alt="VS Code at 50 percent beside the daily visits chart" src="../media/layouts/app5.webp"></a></article>
<article><header>60 / 40 · More code space</header>
<a href="../media/layouts/app6.webp"><img alt="VS Code at 60 percent beside the daily visits chart" src="../media/layouts/app6.webp"></a></article>
</div>

```python
# Start with the editor active and the app already open.
rec.layout("side-by-side", windows=["code", "app"], ratio=0.5)
```

Try `0.4` for wide charts, `0.5` for equal space or `0.6` for longer lines. A requested split raises an error if the content won't fit. [Use automatic fallback](#when-the-code-is-too-wide) to keep recording.

??? example "Use the same short app for all three ratios"

    Save this as `app.py` beside [visits.csv](https://github.com/dataprofessor/showflow/blob/master/src/showflow/examples/csv/visits.csv). Run `streamlit run app.py` in an environment with Streamlit and pandas installed. Use the Streamlit example below with the URL printed in your terminal.

    ```python
    import pandas as pd
    import streamlit as st

    df = pd.read_csv(
        "visits.csv"
    )
    st.title("Daily visits")
    st.bar_chart(
        df, x="Day",
        y="Visits",
        sort=False,
        color="#16B88D",
    )
    ```

## Record a complete example

1. Follow the [managed windows setup](../desktop-setup.md#managed-windows). Run `showflow --version` and `showflow doctor`. On macOS and Windows with 0.1.17, check that `showflow capabilities` reports `side_by_side` as true.
2. In a new folder, save the short `app.py` above and [download visits.csv](https://raw.githubusercontent.com/dataprofessor/showflow/master/src/showflow/examples/csv/visits.csv) beside it. In the active environment, run the following commands. Keep the server running.

```sh
python -m pip install streamlit==1.51.0 pandas==2.3.3 altair==5.5.0
python -m streamlit run app.py --server.port 8501
```

3. In a second terminal, activate the same environment and open the folder containing `app.py`. Save the [recording script](https://github.com/dataprofessor/showflow/blob/master/examples/compare_windows.py) below as `compare_windows.py`. Run `python compare_windows.py`.

```python
from showflow import Browser, Recorder

with Recorder("split", resolution="1080p", fps=30,
              browser=Browser(theme="dark"), browser_padding="5%",
              background="tide") as rec:
    rec.open_editor("app.py", window="code")
    rec.open("http://127.0.0.1:8501", window="app",
             ready_selector=".mark-rect.role-mark path >> nth=4")
    rec.switch_window("code")
    rec.layout("side-by-side", windows=["code", "app"], ratio=0.5)
    rec.layout("single", window="app")
    rec.expect_text("Daily visits")

rec.export("split.mp4")
```

Open `split.mp4`. Look for five green bars, the editor and chart side by side, and the full-width app at the end. Keep `split.project` for later exports. Stop the server with Ctrl+C when finished. To compare widths, change `ratio` and use fresh project and video names.

## Agent prompt

```text
Use Showflow 0.1.16 or later on Linux X11. Follow the Window layouts guide
at https://dataprofessor.github.io/showflow/visual/layouts.md. Run its short
Streamlit app with visits.csv. Verify the live URL and five chart bars.
Show the code and app together at 50/50, then expand the app. Preserve
the code font size. Verify the Daily visits heading and inspect split.mp4.
Return the recording and its script. Report missing prerequisites.
```

## Window combinations

These are variations on the script above. Keep `rec.open_editor` and replace the subsequent calls inside the block with one snippet below. Keep `rec.export` outside the block. The first name identifies the active VS Code window and the second identifies a live browser page. Reuse the same lowercase names throughout your script.

<div class="sf-gallery" markdown>

<div markdown>

**VS Code and Streamlit**

[![VS Code and Streamlit](../media/layouts/app4.webp)](../media/layouts/app4.webp)

Start Streamlit on port 8501. Compare the chart settings with the five rendered bars.

```python
url = "http://127.0.0.1:8501"
rec.open(url, window="app",
         ready_selector=".mark-rect.role-mark path >> nth=4")
rec.switch_window("code")
rec.layout("side-by-side",
           windows=["code", "app"],
           ratio=0.4)
```

</div>

<div markdown>

**VS Code and API documentation**

[![VS Code and API documentation](../media/layouts/docs4.webp)](../media/layouts/docs4.webp)

Check the arguments against the Streamlit chart reference.

```python
url = ("https://docs.streamlit.io/1.51.0/"
       "develop/api-reference/charts/st.bar_chart")
rec.open(url, window="docs",
         ready_selector='h2:has-text("st.bar_chart")')
rec.switch_window("code")
rec.layout("side-by-side",
           windows=["code", "docs"],
           ratio=0.4)
```

</div>

<div markdown>

**VS Code and JupyterLab**

[![VS Code and JupyterLab](../media/layouts/jupyter4.webp)](../media/layouts/jupyter4.webp)

Compare CSV fields with the executed table. Set `notebook_url` to your running notebook and keep credentials private.

```python
url = notebook_url
rec.open(url, window="jupyter",
         ready_selector=".jp-OutputArea-output table")
rec.switch_window("code")
rec.layout("side-by-side",
           windows=["code", "jupyter"],
           ratio=0.4)
```

</div>

<div markdown>

**VS Code and Google Colab**

[![VS Code and Google Colab](../media/layouts/colab4.webp)](../media/layouts/colab4.webp)

Show a public notebook beside the editor. Check access before recording private work.

```python
url = "https://colab.research.google.com/notebooks/intro.ipynb"
rec.open(url, window="colab",
         ready_selector='h1:has-text("Welcome to Colab!")')
rec.switch_window("code")
rec.layout("side-by-side",
           windows=["code", "colab"],
           ratio=0.4)
```

</div>

</div>

## Window transitions

These clips come from the [five-window dashboard tutorial](../features/desktop.md#record-a-five-window-dashboard-tutorial). Showflow captures the live editor and page and composes their window frames. The overview uses the last captured view of each window.

<div class="sf-gallery" markdown>

<div markdown>

**Switch with Mission Control**

![Switch with Mission Control](../media/layouts/switch.gif)

Return from the app to the existing editor before arranging the windows.

```python
rec.switch_window("code")
```

</div>

<div markdown>

**Arrange the windows**

![Arrange the windows](../media/layouts/arrange.gif)

Watch the pointer close Explorer, resize VS Code and drag the browser into place.

```python
rec.layout("side-by-side",
           windows=["code", "app"],
           ratio=0.6)
```

</div>

<div markdown>

**Expand the result**

![Expand the result](../media/layouts/expand.gif)

After saving, give the app the full width before interacting with the chart.

```python
rec.layout("single", window="app")
```

</div>

</div>

## When the code is too wide

`"auto"` tests the requested split. It returns `False` if the content won't fit, leaving the editor at full width. Your script decides what happens next. To reproduce this separate recording, add `st.metric("Total visits", int(df["Visits"].sum()))` after the title in the short app and use the snippet below in place of the split call. The script highlights the metric and switches to the app to check the total.

![Full-width metric line followed by the dashboard total](../media/layouts/fallback.gif)

```python
if not rec.layout("auto", windows=["code", "app"], ratio=0.4):
    rec.highlight("st.metric")
    rec.switch_window("app", ready_selector="text=920")
    rec.expect_text("920")
```

[See how to verify a change after saving](../features/desktop.md#show-a-code-change-beside-its-result)
