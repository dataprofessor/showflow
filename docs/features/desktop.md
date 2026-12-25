# Desktop capture

Use [Linux X11](../GETTING_STARTED.md#desktop-capture) for multiple windows or [Apple Terminal](../tutorials/mac-terminal.md) on a Mac. Recorder editor and terminal methods require [Showflow 0.1.10 or later](../GETTING_STARTED.md#install-showflow).

## Streamlit app framing

The Streamlit app surface in `tutorial.py record` defaults to 150% magnification. Use `--app-zoom 125%` or set `recording.app_zoom` in a preferences file. Use 100% to restore the original size. The app uses a smaller CSS viewport and higher device pixel ratio. Chrome, the editor and the terminal keep their own scale. An explicit general zoom or first app scene zoom replaces the default. If both are set explicitly, the two factors multiply. A narrower viewport can trigger responsive layouts, so review wider dashboards before publishing.

## Planning and recording a coding tutorial

The supervising agent interprets the goal, reviews official sources and selects targets. The planner suggests a sequence, topics and success checks using simple rules. A matching CSV to Streamlit goal also gets a complete example. For other goals the agent supplies the relevant files, selectors and citations or uses the live browser tools. No external model service is required by the scripts.

### Where to record

- Open an existing `.ipynb` in [Google Colab](https://research.google.com/colaboratory/faq.html). The agent accepts accessible Colab URLs or public GitHub notebook links. For local files, obtain an accessible link or explicit permission before uploading. Verification with nbclient happens off camera and makes no claim of execution on a Colab runtime.
- Use a real standalone terminal application for CLI commands by default. Use the integrated terminal only when showing code in desktop VS Code. Click the prompt before typing. After `streamlit run`, keep the successful startup and printed local URL visible. Open that URL in the browser, then show a four-finger swipe up into Mission Control, move the pointer to the browser preview, select it and expand it. Verify the running app. Never cut directly from the command to the app or invent a missing window. Showflow renders this macOS-style gesture from the two captured windows. It does not send a physical trackpad gesture.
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

Desktop tutorials use `--app-transition mission-control` by default. The recorder animates the two captured windows over the configured background with a simulated Spaces strip and Dock. Each switch adds 1.4 seconds. The selected window settles near the incoming pointer position, shows a blue outline and title, then expands. Set `window_title` on the incoming timeline scene to customize the hover label. Moving into the VS Code terminal stays continuous. Use `--app-transition fade` or `--app-transition cut` for a shorter switch. The same option works with `export.py` on saved desktop projects.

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
