# Desktop capture

**First desktop recording?** Choose the workflow that matches your goal.

- [Show VS Code beside a live app](../visual/layouts.md#record-a-complete-example) on Linux X11 or with the 0.1.17 Mac and Windows preview. The recorder arranges the windows.
- [Capture an entire display](../tutorials/streamlit.md) to reproduce the homepage GIF with manually positioned windows.
- [Record a terminal](../desktop-setup.md#terminal-recording) on macOS 15+ or Linux.
- [Switch between browser pages](#switch-between-a-web-app-and-a-notebook) on Windows, macOS or Linux with Showflow 0.1.16 or later.

For a guided explanation with narration and checks, continue to the [five-window lesson](#record-a-five-window-dashboard-tutorial).

## Streamlit app framing

The Streamlit app surface in `showflow tutorial record` defaults to 150% magnification. Use `--app-zoom 125%` or set `recording.app_zoom` in a preferences file. Use 100% to restore the original size. The app uses a smaller CSS viewport and higher device pixel ratio. Chrome, the editor and the terminal keep their own scale. An explicit general zoom or first app scene zoom replaces the default. If both are set explicitly, the two factors multiply. A narrower viewport can trigger responsive layouts, so review wider dashboards before publishing.

## Planning and recording a coding tutorial

The supervising agent interprets the goal, reviews official sources and selects targets. The planner suggests a sequence, topics and success checks using simple rules. A matching CSV to Streamlit goal also gets a complete example. For other goals the agent supplies the relevant files, selectors and citations or uses the live browser tools. No external model service is required by the scripts.

### Where to record

- Open an existing `.ipynb` in [Google Colab](https://research.google.com/colaboratory/faq.html). The agent accepts accessible Colab URLs or public GitHub notebook links. For local files, obtain an accessible link or explicit permission before uploading. Verification with nbclient happens off camera and makes no claim of execution on a Colab runtime.
- For every switch to another window, including a return to a previous window or a switch between windows of the same app, show a four-finger swipe up into Mission Control. Move the pointer to the destination preview, select it and let it expand before interacting. Use both real window captures. Report missing captures instead of inventing a window. Keep tab changes, pane changes and VS Code integrated terminal focus continuous within one window. Use a cut or fade only when explicitly requested.
- Use a real standalone terminal application for CLI commands by default. Use the integrated terminal only when showing code in desktop VS Code. Click the prompt before typing. After `streamlit run`, keep the successful startup and printed local URL visible. Open the reported URL in the browser and verify the running app after the switch. Showflow renders this macOS-style gesture from the two captured windows. It does not send a physical trackpad gesture.
- Explain a Streamlit app's Python file in VS Code. Keep the same editor open while launching the verified app in the [integrated terminal](https://code.visualstudio.com/docs/terminal/basics) with a [Bash profile](https://code.visualstudio.com/docs/terminal/profiles). Show the running app in Chromium after the server responds. CSV input alone does not add a notebook scene.
- In a mixed lesson, set the notebook scene's `url` to its accessible Colab or public GitHub link and choose a target from the actual Colab page. The notebook is never copied into the VS Code workspace. Use the live agent for a standalone notebook.

```sh
showflow agent "Walk through this notebook" \
  --url https://github.com/googlecolab/colabtools/blob/main/notebooks/colab-github-demo.ipynb \
  --output renders/Colab
```

The Streamlit code walkthrough defaults to Microsoft Visual Studio Code desktop on Linux x86-64. The recorder starts a fresh [VS Code profile](https://code.visualstudio.com/docs/configure/command-line) and a private Xvfb display. It captures the application's Electron workbench through [Playwright](https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp). The native editor and Bash scenes use the full frame. The workbench is rendered at 150% for legible menus, Outline and Timeline. The code stays at an effective 24 pixels per 1080p frame. When the lesson includes Bash, the panel stays open below the editor. The cursor moves to the prompt and clicks it, the recorder checks keyboard focus, then types the command and checks the visible text before pressing Enter. Editor and terminal scenes share a window and never fade between them. Only browser scenes get the configured browser toolbar. With the Mac appearance and at least 36 design pixels of padding, the recorder styles the temporary VS Code window with traffic lights and adds an app-specific desktop menu. The status icons are simulated and the clock shows the capture start time. The underlying application is VS Code for Linux. Ubuntu keeps its native controls. Mac tutorials default to the bundled `tide` wallpaper. Set `background` in the recording profile to override it.

The cursor follows a gently asymmetric arc with less curvature for short trips. Word boundaries and punctuation slow the typing rhythm. Smart framing holds the full editor for wide rows, keeps the camera continuous within an app, and eases into small chart targets that have a tooltip. A window switch resets the framing before the next app takes focus.

### Dock styles

Desktop Mission Control transitions default to `modern` with eight colorful generic tiles. Select `minimal` for a monochrome Dock. Both use [Tabler Icons](https://tabler.io/icons) under the MIT license. Select `custom` to use a [local icon sheet](cursor.md#local-keyboard-and-dock-assets) you have permission to use. The project stores the style name. A custom export needs the same sheet on the rendering machine.

Pass `dock_style="minimal"` to `Agent` or change the style when exporting an existing desktop lesson. Browser-only recordings and transitions without Mission Control have no Dock.

```python
from showflow import export

export("Studio.project", "minimal.mp4", dock_style="minimal")
```

The CLI accepts `--dock-style modern|minimal|custom` on `showflow tutorial record` and `showflow export`.

Desktop tutorials use `--app-transition mission-control` by default. The recorder animates the two captured windows over the configured background with a simulated Spaces strip and Dock. Each switch adds 1.4 seconds. The selected window settles near the incoming pointer position, shows a blue outline and title, then expands. Set `window_title` on the incoming timeline scene to customize the hover label. Moving into the VS Code terminal stays continuous. Use `--app-transition fade` or `--app-transition cut` for a shorter switch. The same option works with `showflow export` on saved desktop projects.

Use an installed VS Code desktop binary or set VSCODE_DESKTOP to the executable. Run bash scripts/setup-desktop.sh to install the pinned Microsoft Linux x64 build locally if missing. Install Xvfb, xauth and xkbcomp on the host. The setup scripts store tools under `$XDG_DATA_HOME/showflow/.tools` (by default `~/.local/share/showflow/.tools`). The script can download Xvfb for Debian 13 and verifies both downloads by checksum. The desktop process uses a temporary folder containing only reviewed, verified assets. The recorder grants workspace trust only to this folder to run the lesson. Use a trusted, private machine because the ephemeral local debugging port controls the editor. Never point the recorder at a personal profile. No user settings or open windows are required.

The earlier browser IDE remains available explicitly with bash scripts/setup-vscode.sh and showflow tutorial record --editor web. The default is --editor desktop. The desktop installer and editor are separate from the recorder ZIP. The CSV example uses synthetic data.

From the repository root with the recorder dependencies installed, choose a fresh output directory and run the following commands.

```sh
bash scripts/setup-desktop.sh
D=renders/CSV-Lesson
showflow tutorial plan "Turn a CSV into a Streamlit bar chart with pandas" --output "$D/Streamlit.plan.json"
showflow verify src/showflow/examples/csv/check.py --env .lesson-env --requirements src/showflow/examples/csv/requirements.txt \
  --asset src/showflow/examples/csv/visits.csv --asset src/showflow/examples/csv/app.py --notebook src/showflow/examples/csv/explore.ipynb \
  --expected "Peak: Thursday, 242 visits. Chart rendered." --report "$D/verification.json"
showflow tutorial record --root src/showflow/examples/csv --env .lesson-env --verification "$D/verification.json" \
  --plan "$D/Streamlit.plan.json" --output "$D/Streamlit.mp4"
```

Review trusted inputs before running them. A virtual environment isolates packages and provides no security boundary. The verifier installs exact direct dependencies, checks dependency consistency, executes a notebook and test script in a temporary directory, and records the environment, file hashes, stderr and output. The recorder checks these hashes, the expected text and installed versions before starting. The test script defines what success means. The demo checks five rows, the peak and the app's chart, then the live browser checks the number of bars and Thursday's tooltip.

Use src/showflow/examples/csv/scenes.json as the scene format. Each scene names a surface, action, target, caption, documentation keys and optional adaptation. A browser surface accepts an HTTPS URL. The terminal supports show and a fixed Streamlit launch of the verified Python filename. Edit the generated plan before recording. Use --draft for a 1080p proof. Timing is automatic.

### Preferences and corrections

Edit src/showflow/recorder-profile.json to persist project defaults or pass --preferences my-profile.json to `showflow agent`, `showflow tutorial` plan and `showflow tutorial` record. An override can contain only the values you want to change, for example `{"audience":"New Python users","recording":{"pace":"guided","theme":"light"},"auto_correct":true}`. Explicit agent flags take precedence. The underlying `showflow record` defaults are unchanged.

When QA and auto_correct are enabled, the recorder examines the timeline and samples the rendered video. It can try a different caption position or contrast, reduce zoom, or add reading time. It renders at most one offline candidate from the project and accepts it only when flags decrease with no new flags. The original remains available. Review the selected path and remaining issues in the corrections JSON. To run this pass independently, use `showflow repair renders/CSV-Lesson/Streamlit.mp4` with the corresponding project and QA files. Review key frames manually because these checks are heuristic.

### Drag to select code in VS Code

When a VS Code editor hover targets a line that runs off the right edge, the recorder drags the Explorer divider left before measuring the selection. For a multiline highlight it checks every line in the block. It leaves the layout alone if the code fits, keeps at least 180 CSS pixels for Explorer, and retains the new width for later steps. Set `"auto_sidebar": false` on a step to preserve the current width. Very long lines may still require reformatting. The recording log includes `geometry.sidebar_resize` when the divider moves.

For an editor hover, the recorder looks for a single backtick-delimited reference in the caption. When it occurs exactly once on the targeted line, the cursor drags over it. If no selection can be inferred the recorder uses an ordinary hover. To specify a function, argument, value or multiline block, set `highlight` to the exact visible text. The first character must be on the targeted row. Use `occurrence` (starting at 1) for repeated matches or `highlight: false` for a plain hover.

```json
{
  "surface": "editor",
  "action": "hover",
  "target": ".monaco-editor .view-line:has-text('x=')",
  "highlight": "x=\"Day\", y=\"Visits\"",
  "caption": "Map `Day` to the x-axis and `Visits` to the y-axis.",
  "sources": ["chart", "x", "y"]
}
```

The recorder measures the actual rendered glyphs, holds the mouse down while moving across them and checks the ending column and character count in VS Code's English status bar. Each drag frame comes from the editor. Use visible, unwrapped lines and preserve spaces and line breaks in multiline selections. Explicit mismatches stop the capture. The demo uses a temporary workspace named `streamlit-demo`. The Command Center displays that folder name. Bash supplies the `$` prompt automatically.

### Directing the editor and terminal

The recorder measures selected glyphs for camera framing and QA. Smart camera includes the surrounding expression when it fits, stays wide for divider gestures and reuses framing for nearby details. A missed selection is measured again and retried once at reduced speed. After a successful drag the cursor moves into nearby whitespace when available. Use `"park_after": false` to leave it in place.

For a Python keyword argument, a caption like “Show the `sort` argument” selects `sort=False`. “Show the value of `sort`” selects `False`. “Review the entire `st.bar_chart` call” can select a complete visible call. A pair of references can select a short contiguous span. Use an explicit highlight for ambiguous or off-pattern examples.

When the integrated terminal is visible, the recorder can drag the horizontal divider down for a low code block or up to fit terminal output. Launch steps request 10 visible rows by default. Set `terminal_rows` to a positive integer to change that goal or `auto_panel` to false to leave the divider alone. Available panel space limits the adjustment. Start each step on a line already mounted in the editor.

### Recording a verified edit

Run verification against the **finished** app. In a trusted tutorial plan use an editor hover with an explicit old value and its replacement. For example, the verified source must contain the blue value exactly once.

```json
{
  "surface": "editor",
  "action": "hover",
  "target": ".monaco-editor .view-line:has-text('color=')",
  "highlight": "#F97316",
  "replace_with": "#3A8EEE",
  "caption": "Change the bar color to blue and save the file.",
  "sources": ["chart"]
}
```

The recorder works backward from the verified result to prepare the initial temporary file. It selects the old text, enters the new text with variable timing, saves and compares the actual file with the planned result. Replacements must be printable single-line fragments and precede launch. Longer fragments over 45 characters are inserted together. The original file stays unchanged. The launch step verifies the final file again before running Streamlit. A failed comparison stops the recording. Review the captured frames and the selected MP4 in the corrections report.

## Switch between a web app and a notebook

Keep the app and notebook in separate browser windows so viewers can follow a round trip. Start both services before this example. Use the live URLs and visible selectors from your session. The example assumes an executed JupyterLab notebook with a table and a Streamlit bar chart.

```python
from showflow import Recorder

with Recorder("visits", browser_padding="5%", background="tide") as rec:
    rec.open(app_url, window="app", ready_selector=".mark-rect.role-mark")
    rec.open(notebook_url, window="jupyter", ready_selector=".jp-OutputArea-output table")
    rec.expect_text("242")
    rec.switch_window("app", ready_selector=".mark-rect.role-mark")

rec.export("visits.mp4")
```

For Google Colab, use an accessible notebook URL, `window="colab"` and a visible marker from that notebook. Never upload files or record a login without approval. Each name creates an isolated browser context with separate cookies. Use public labels because they appear in the overview. The original unnamed window is `main`. Use this API with a Recorder-managed browser. External Playwright pages and raw desktop capture have separate lifecycles.

`open` navigates. Omit the window name to stay in the active window. `switch_window` returns without reloading. Export uses the two captured views to animate a four-finger swipe, pointer selection and expansion. Same-window actions stay continuous. To override the default, pass `app_transition="cut"` or `"fade"` to export.

## Record a five-window dashboard tutorial

On Linux X11, use named windows to combine browser sessions, the native VS Code workbench and a standalone GTK/VTE terminal in a single editable project. Each new name gets a position in the Mission Control overview. The overview uses the last recorded view of each previous window. It never shows a future scene before the window is introduced. When a window returns, Showflow captures its current state.

Prepare the desktop and Python environment above, plus the VTE dependencies for standalone terminal capture. Install the words extra and run `showflow download` for local Kokoro speech. From a trusted checkout, execute `src/showflow/examples/csv/explore.ipynb` in JupyterLab with the adjacent `visits.csv`. Save it with the table output visible. Provide its accessible URL in `NOTEBOOK_URL` privately. Port 8501 must be available.

Run [the full example](https://github.com/dataprofessor/showflow/blob/master/examples/dashboard_windows.py) with `python examples/dashboard_windows.py`. It opens on the notebook data, types imports and data loading in separate narrated steps, then visits the chart reference before adding the chart. It launches the app and changes the bar color in the original editor. The notebook is a prerequisite. The script does not upload it or sign in to a service.

For your own walkthrough, use the following pattern with a reviewed app file and a prepared environment. Choose lowercase window names and reuse them exactly in `switch_window` and `layout`. Names are case-sensitive.

```python
from showflow import Recorder

with Recorder("project", resolution="1080p", fps=60, browser_padding="5%") as rec:
    rec.open(notebook_url, window="jupyter", ready_selector=".jp-OutputArea-output table")
    rec.open(docs_url, window="docs")
    rec.open_editor("app.py", window="code")
    rec.highlight("st.bar_chart")
    rec.open_terminal(window="terminal", env=".lesson-env")
    rec.run("streamlit run app.py", wait_for_url="http://127.0.0.1:8501")
    rec.open("http://127.0.0.1:8501", window="app", ready_selector=".mark-rect.role-mark")
    rec.switch_window("code")
    rec.layout("side-by-side", windows=["code", "app"], ratio=0.6)
    rec.replace("#3A8EEE", "#16B88D")
    rec.save(ready_selector='path[fill="#16B88D" i] >> nth=4')
    rec.expect_text("920")
    rec.layout("single", window="app")

rec.export("draft.mp4", quality="draft", workers=2)
rec.export("tutorial.mp4", quality="fast", workers=2, qa="privacy")
```

The editor and shell share a disposable directory with a copy of the source and adjacent CSV files. Pass an empty file and use `rec.replace("", source)` to type from scratch. Later replacements must start on a visible line and match one unique fragment. A save verifies the file against the requested content. Shell commands run on the host with your permissions. Review them first. A disposable directory is not a security boundary. Named native windows require a managed Recorder and Linux desktop tools. Unnamed desktop calls retain their existing workflow.

Use `wait_for_url` for a long-lived local HTTP server. The recorder checks the address in the terminal output and connects to its port. Follow that with a visible browser check. A running server occupies its shell. Use a different named terminal to run more commands.

With `qa="privacy"`, local Tesseract checks a representative frame per scene for likely credentials. This adds review warnings. It does not blur the output or guarantee that every secret is found. Inspect the exported video before sharing, especially terminal output, other windows in the overview and notebook cells.

With smart camera framing, a VS Code selection stays at the original scale when the selected text and its surrounding lines fit inside the measured editor pane. The drag highlight draws attention to the code. Set a numeric camera zoom at export to override this behavior. Standalone terminal scenes in a lesson use a 16:9 capture area so text and window controls keep their proportions.

## Show a code change beside its result

[Compare window layouts](../visual/layouts.md) to see split ratios, window pairs and transitions from real captures.

Use this layout when an edit changes a live browser view. Open the page first and switch back to the named editor through Mission Control. The editor must be active. The first name goes on the left. The second names the existing browser session. Use a ratio from 0.4 to 0.6 for the editor. The recorder checks the visible lines at their original font size and checks the browser width. When the sidebar is open, the pointer clicks the VS Code sidebar toggle before resizing. If a line is too long, give the editor more width or use a single window. The dashboard example uses a 60/40 split.

- `rec.layout("side-by-side", windows=["code", "app"])` requests the split and raises if it won't fit.
- `rec.layout("auto", windows=["code", "app"])` returns `False` and restores the original sizes if either view is too narrow. In that case save normally, then use `switch_window("app", ready_selector=...)`.
- With `Recorder(layout="auto", teaching=Teaching())`, returning from a browser to a named editor with `stage="refinement"` tries this layout automatically. Check `rec.is_paired` before requesting a paired save. The default is single window.
- While paired, `rec.save(ready_selector=..., timeout=10000)` checks that the target starts hidden or absent, verifies the saved source, captures the live page while it updates and waits for the new target. Use a selector unique to the changed state. The timeout is in milliseconds. A save without a selector samples the browser for one second and only verifies the file.
- Use `rec.expect_text("920")` to check a value that should stay unchanged. Call `rec.layout("single", window="app")` to expand the visible page before interacting with it. Choose `window="code"` to expand the editor instead.

This feature pairs one named desktop VS Code window with one managed browser page on [supported computers](../desktop-setup.md#managed-windows). Both views are sampled during editing. A fast rerun may complete between samples. The layout uses mouse gestures by default. The pointer resizes VS Code by its right edge, grabs the exposed browser title bar and positions the browser alongside the code. To expand a view, the pointer drags the shared edge back across the desktop. Showflow drives an X11 pointer on a private display and uses the measured drag to resize the live views and position their captured frames. Window decorations and stacking are composed by Showflow. This works without touching the user's own desktop.
