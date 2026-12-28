"""Generate a API reference using Showflow's Python signatures."""
import ast
import re
from pathlib import Path
root = Path(__file__).resolve().parents[1]
pages = {
    'browser_tools': {'BrowserWorker':'Reuse Chromium across isolated jobs.', 'BrowserAdapter':'Expose a guarded set of actions to a planner.', 'benchmark_browser':'Measure cold and warm read-only jobs on public pages.'},
    'agent_browser': {'AgentBrowser':'Inspect and record approved read-only browser interactions.'},
    'backends': {'capabilities': 'Inspect capture prerequisites on this computer without requesting screen access.'},
    "teaching": {"Teaching": "Plan and review browser lessons and a verified Streamlit build."},
    'planning': {'preflight': '**Since 0.1.12.** Check a read-only browser plan and local dependencies.'},
    'privacy': {'Privacy': '**Since 0.1.11.** Mask sensitive browser elements by default.', 'redact_video': '**Since 0.1.11.** Write a separate MP4 with selected regions hidden.'},
    'quick': {'record': 'Capture and export a single MP4 on successful exit.'},
    'session': {'Recorder':'Capture a browser project or drive a supported native session. Use a context manager, then export the finished recording.'},
    'api': {'Project':'Load an existing project directory and export without repeating actions.', 'export':'Render a saved project as an MP4. Narration is off by default.', 'Browser':'Choose the browser frame, platform appearance, theme and page zoom.', 'Camera':'Control framing and maximum zoom.', 'Cursor':'Choose cursor style, movement and speed.', 'Caption':'Configure caption placement and styling.', 'Audio':'Configure keyboard and click sounds.', 'Narration':'Select a local voice or hosted speech provider.'},
    'playwright_record':{'record_page':'Capture an existing synchronous Playwright page as MP4.', 'async_record_page':'Capture an existing asynchronous Playwright page as MP4.'},
    'desktop':{'record_desktop':'Capture a display or selected Mac windows to a silent MP4.',
               'prepare_playback':'Prepare a local MP4 in a Chromium tab before switching to it.',
               'mac_windows':'List selectable windows on the main Mac display.'},
    'agent_cursor':{'replace_agent_cursor':'Replace a moving blue pointer using aligned, cursor-free source frames.'},
    'interchange':{'export_hyperframes':'Export a clean MP4 and editable captions as a local HyperFrames composition.'},
    'workflow':{'Agent':'Plan and record a walkthrough from an intent and trusted sources.'}
}
out = [
    '# Python API reference',
    'Use Python 3.11–3.13 on macOS, Windows or Linux. These signatures follow the repository. '
    'These examples use Showflow 0.1.17. '
    'Check your version with `showflow --version`. '
    '[Install or upgrade Showflow](GETTING_STARTED.md#install-showflow).',

]

# The examples use the public package namespace. Signatures come from the source
# so documenting a new argument never requires importing browser dependencies.
guides = {
    'BrowserWorker':'Use a context manager and one session at a time. See [worker isolation](agents/browser.md#reuse-chromium).',
    'BrowserAdapter':'Use a trusted Python callback or isolate the planner with the [driver](agents/browser.md#connect-an-agent-without-giving-it-a-shell).',
    'benchmark_browser':'See [browser benchmarks](agents/browser.md#measure-browser-performance). Use approved endpoints that are safe to read repeatedly.',
    'AgentBrowser': 'Use a context manager. See [guarded browser sessions](agents/browser.md) for local profiles, site compatibility and security boundaries.',
    'capabilities': 'Returns a dictionary with platform, backend, browser, editor, terminal, full_display, multi_window, side_by_side, screen_recording_permission and reasons. See [managed windows](desktop-setup.md#managed-windows). Run showflow doctor for a live browser check.',
    "Teaching": "Pass `teaching=Teaching()` to Recorder and use `stage=` on actions. See [lesson approaches](features/teaching.md).",
    'preflight': 'Tutorial outlines receive a structural continuity check only. For browser plans use `inspect=True` to visit the starting URL or `follow=True` to check approved destinations without clicking. See [recording plans](agents/local.md).',
    'Privacy': 'Use CSS selectors to cover additional fields. See [privacy and redaction](features/privacy.md).',
    'redact_video': 'Returns the sample count, regions, mode and audio setting. See [local OCR and manual regions](features/privacy.md).',
    'record': 'Use `rehearsal=True` for read-only browser plans and `quality_check=True` for export checks. Call `rec.report()` after the recording block. See [plans and checks](agents/local.md). Use `with showflow.record("demo.mp4") as rec:` with a fresh output path. See [presets and verification](features/verification.md).',
    'Recorder': """**Returns** a context manager. Use a new project name or path (a unique name is generated if omitted). Pass a synchronous Playwright `page` to use your own browser. Capture at `1080p` or `4k`, at 30 or 60 fps. Set `browser`, `camera`, `cursor`, `captions` and `audio` with the configuration objects below. A boolean also works for captions.

Set `theme="light"` to override Browser.theme. Pair `background="sapphire"` with `background_theme="dark"` for independent [Spectrum backgrounds](visual/spectrum.md). Enable `quality_check=True` for [window consistency checks](features/review.md#window-consistency).

`backend="auto"` selects the host capture path. Use `browser` to disable desktop actions or require the native host with `x11`, `screencapturekit` or `windows`. See [setup](desktop-setup.md#managed-windows). The argument `environment` selects `macos` or `ubuntu` styling and the default terminal shell. Linux X11 supports Bash and zsh. Apple Terminal requires macOS appearance and zsh. `terminal_transparency` is a fraction from 0 to 1. Styling cannot enable a different operating system's capture APIs.

```python
from showflow import Recorder

with Recorder("lesson", resolution="1080p", fps=30, captions=True) as rec:
    rec.open("https://docs.python.org/3/")
    rec.click("Tutorial", caption="Open the Python tutorial")
    rec.page.wait_for_url("**/tutorial/index.html")
    rec.show("css=h1")
rec.export("lesson.mp4")
```

**Browser actions** return a dictionary with timing or geometry data. Call them inside the context. A target can be unique exact text, a selector such as `css=h1` or a synchronous Playwright locator. Optional scene arguments include `caption` (one line), `narration` (saved for export) and `hold` (seconds). See [browser automation](features/browser.md).

**Native sessions** require Showflow 0.1.10 or later. Use a fresh recorder and open the editor or terminal first. After the context exits, call `rec.export("session.mp4")` with a new filename. [Desktop setup](features/desktop.md) · [Terminal example](tutorials/mac-terminal.md)""",
    'Project': """Use a **path** to a complete folder. The examples assume you ran the [Quickstart](GETTING_STARTED.md#quickstart).

```python
from showflow import Project

project = Project.load("tutorial")
project.export("review.mp4", quality="draft")
```

[What to keep](projects.md) · [Render options](#export)""",
    'export': """**Returns** a statistics dictionary. Supply a Project or project path, then an MP4 destination. With `preflight=True`, pass `None` as output to get an estimate without rendering.

| Option | Accepted values |
| --- | --- |
| narration | Boolean or [Narration](#narration). True selects local Kokoro. |
| quality | `draft` (720p30), `fast`, `balanced` or `quality` |
| resolution | `source`, `720p`, `1080p`, `vertical`, or `4k` from 4K input |
| fps | 30 or 60. Omit to keep the source cadence. |
| captions | Boolean or [Caption](#caption). Omit to use the saved settings. |
| sync | `scene` or `action` for narration and reading time. |
| subtitles | A list of text tracks such as `["srt", "vtt"]`. |
| caption_opacity | Number from 0 to 1 or percentage string |
| pacing | `original`, `reading`, `adaptive` or `compact` |

```python
from showflow import export

stats = export("tutorial", "small.mp4", resolution="720p", fps=30)
```

[Re-export a capture](features/export.md)""",
    'Browser': 'Choose a Chromium frame (`chrome`, `safari` or `none`). Use `macos` or `ubuntu` for os. Safari styling needs macOS appearance. Theme accepts `light`, `dark` or `system`. Set `zoom="auto"` for automatic page fitting or choose a factor such as 1.2 for 120%. [Browser styling](features/appearance.md)',
    'Camera': 'Mode accepts `smart`, `fixed` or `off`. Limit magnification to 1–3 with max_zoom. Enable smooth to ease transitions. [Camera guide](features/camera.md)',
    'Cursor': 'Style follows the frame with `auto` or use `mac` or `ubuntu`. Speed ranges from 0.05 to 5. Choose `natural` or `direct` movement. [Pointer controls](features/cursor.md)',
    'Caption': 'Enable captions to display scene text. Combine top or bottom with left, center or right, e.g. `top-left`. Pick a font and a hex badge color. Opacity overrides transparency. Both styles default to bottom-left placement and 42% background transparency (58% opacity). Use `style="lower-third"` for a heading and description. Pass a string or a dictionary with `heading` and/or `text` to each action. [Caption styling](features/captions.md)',
    'Audio': 'Enable keyboard and click sounds independently. Set keyboard_volume from 0 to 1. Voice settings belong to Narration. [Keyboard sound](features/cursor.md#keyboard-sound)',
    'Narration': """**Returns** a speech configuration. Run `showflow download` once for Kokoro. Pass the object to [export](#export). Hosted calls send text to the provider and can incur charges.

| Field | Meaning |
| --- | --- |
| provider, voice, model | `kokoro` uses stock voices. `piper` takes an ONNX model path without a voice. `fish`, `assemblyai` and `elevenlabs` use provider IDs. |
| speed, volume | Speech rate from 0.5 to 2 and gain from 0 to 1 |
| cache, persistent | Reuse speech. Persistent storage requires a hosted provider and caching enabled. |
| credentials | Optional path to a private credentials file |
| pronunciation | Map words to spoken replacements. Defaults to an empty dictionary. |
| script | Optional JSON path overriding the project's narration lines |

```python
from showflow import Narration

voice = Narration(voice="af_heart", speed=1.05)
voice.preview("Open the Python tutorial.", "voice.wav")
```

[Voices and credentials](features/narration.md)""",
    'Agent': """Choose `instructional_detail="beginner"`, `"standard"` or `"advanced"`. Use `plan(..., browser_only=True)` to flag unsupported terminal and editor steps. See [offline skills](agents/skills.md).

`from showflow import skill` exposes `skill.list_skills()` (sorted names), `skill.read(name)` (Markdown) and `skill.install(directory)` (new snapshot paths only). Use the `showflow skills` CLI for version-matched project links or global discovery.

**Returns** a Python controller. Choose the `dataprofessor` preset or None. Supply a trusted planner callable for custom actions, an optional lesson environment path (`env`), and recorder fps and resolution plus optional export narration. Browser tours run across platforms. Native coding lessons require Linux. No hosted language model is required.

```python
from showflow import Agent

agent = Agent()
print(agent.plan("Tour the Python documentation"))
```

[Planner examples](agents/tools.md) · [Coding agent prompts](agents/index.md)""",
    'prepare_playback': 'Use a dedicated Playwright Chromium context with a supported codec. Call tab.bring_to_front() and start playback after preparation. Review the file URL for private paths.',
    'mac_windows': 'On macOS 15+ use mac_windows() for IDs and app names. Only request titles=True in a private setting.',
    'replace_agent_cursor': 'Pass a source MP4 and a new destination. Use clean= for a synchronized cursor-free recording or supply a sibling .clean.mp4. See [cursor repair](../NATIVE_CAPTURE.md#repair-a-recorded-agent-pointer).',
    'export_hyperframes': 'Use a fresh output folder. Supply captions as ordered dictionaries with start, end and caption fields in seconds. Include only reviewed local media assets. See [capture instructions](../NATIVE_CAPTURE.md).',
    'record_desktop': """**Linux X11 or macOS 15+ preview.** On a Mac, explicitly pass display="main" to capture everything on the primary display. Omit xauthority. Yields the absolute output Path. Pass a private display string and an MP4 path. Use 30 or 60 fps and a scale above 0 through 1. On Mac pass windows with a nonempty list of mac_windows IDs to restrict capture. A menu bar or wallpaper requires a selection.

Use `xauthority` for the Xauthority file path and `draw_mouse` to include the pointer.

```python
import os
import time
from showflow import record_desktop

# Set PRIVATE_DISPLAY to a prepared, isolated X11 display.
with record_desktop("desktop.mp4", display=os.environ["PRIVATE_DISPLAY"]):
    time.sleep(3)
```

[Prepare a private display](GETTING_STARTED.md#desktop-capture) · [Record two windows](tutorials/streamlit.md)""",
}

for name, settings, arg in [
    ('Browser', 'theme="dark", zoom=1.2', 'browser'),
    ('Camera', 'mode="smart", max_zoom=1.25', 'camera'),
    ('Cursor', 'speed=0.4', 'cursor'),
    ('Caption', 'enabled=True, opacity="70%"', 'captions'),
    ('Audio', 'keyboard=False, clicks=True', 'audio'),
]:
    guides[name] += f"""

Returns a configuration object. Pass it to [Recorder](#recorder).

```python
from showflow import Recorder, {name}

with Recorder("{arg}-demo", {arg}={name}({settings})) as rec:
    rec.open("https://docs.python.org/3/", caption="Python documentation")
rec.export("{arg}-demo.mp4")
```"""

for name in ('record_page', 'async_record_page'):
    prefix, wait = ('async ', 'await ') if name.startswith('async') else ('', '')
    guides[name] = f"""Yields the caller's Playwright page. Keep the viewport fixed and the page open. Supply the MP4 destination, fps (30 or 60) and show_actions to include Playwright annotations. Use this inside your existing {prefix or 'sync '}script with a live `page`.

```python
from showflow import {name}

{prefix}with {name}(page, "docs.mp4"):
    {wait}page.goto("https://docs.python.org/3/")
    {wait}page.wait_for_timeout(1500)
```

[Complete Playwright example](features/browser.md#record-an-existing-playwright-page) · [Editable alternative](#recorder)"""

methods = {
    'BrowserWorker.session': ('Open an isolated job with AgentBrowser options.', 'with worker.session(mode="fast") as browser:\n    browser.open(home)'),
    'BrowserAdapter.dispatch': ('Submit a single checked action.', 'adapter.dispatch({"action":"snapshot","delta":True})'),
    'BrowserAdapter.run': ('Ask a trusted planner for one action at a time.', 'adapter.run(choose, limit=12)'),
    'AgentBrowser.visual_target': ('Locate one image-only button with local OCR. Requires visual=True.', 'ref = browser.visual_target("Show details")'),
    'AgentBrowser.replay': ('Recheck a named rehearsal before each interaction.', 'browser.replay("tour")'),
    'AgentBrowser.preflight': ('Verify saved login markers off camera.', 'browser.preflight([home])'),
    'AgentBrowser.open': ('Visit a reviewed URL and return a snapshot.', 'browser.open(home)'),
    'AgentBrowser.snapshot': ('List matching labels and temporary references.', 'browser.snapshot("Docs")'),
    'AgentBrowser.click': ('Check a link destination or newly visible result.', 'browser.click("Docs", expect="Documentation")'),
    'AgentBrowser.rehearse': ('Check a sequence then perform real reads off camera.', 'browser.rehearse([{"action":"click","target":"Docs"}])'),
    'AgentBrowser.scroll_to': ('Bring a reviewed item into view.', 'browser.scroll_to("Docs")'),
    'AgentBrowser.expect_visible': ('Verify exact visible text.', 'browser.expect_visible("Documentation")'),
    'AgentBrowser.recording': ('Keep guarded actions in a new project on success.', 'with browser.recording("guide"):\n    browser.click("Docs")'),
    "Teaching.beginner": ('Beginner with recap. Override any default by keyword.', 'from showflow import Teaching\nlesson = Teaching.beginner(objective="Build a Streamlit chart")'),
    "Teaching.quick_tip": ('Short advanced demonstration. Override any default by keyword.', 'from showflow import Teaching\nlesson = Teaching.quick_tip(objective="Build a Streamlit chart")'),
    "Teaching.workshop": ('Learn by building with preview, practice and recap. Override any default by keyword.', 'from showflow import Teaching\nlesson = Teaching.workshop(objective="Build a Streamlit chart")'),
    "Teaching.troubleshooting": ('Diagnose and fix a failure. Override any default by keyword.', 'from showflow import Teaching\nlesson = Teaching.troubleshooting(objective="Build a Streamlit chart")'),
    "Teaching.code_along_lesson": ('Pause for hands-on practice. Override any default by keyword.', 'from showflow import Teaching\nlesson = Teaching.code_along_lesson(objective="Build a Streamlit chart")'),
    "Teaching.dataprofessor": ('Automatic approach with strict source checks. Override any default by keyword.', 'from showflow import Teaching\nlesson = Teaching.dataprofessor(objective="Build a Streamlit chart")'),
    "Teaching.behavior": ('Inspect guidance, default zoom, typing speed and focus.', 'print(lesson.behavior())'),
    "Teaching.focus_code": ('Select a literal Python span for this audience.', 'lesson.focus_code("data = read(path)", "path")'),
    "Teaching.pause_for": ('Compute seconds for a teaching pause.', 'lesson.pause_for("prediction")'),
    "Recorder.reference": ('Check an official passage before the next strict recording action.', 'rec.reference("https://docs.python.org/3/library/functions.html", "enumerate")'),
    "Recorder.choreograph": ('Link two or more visible selections to one spoken sentence. Requires local word timing.', 'rec.choreograph("Use Day to label the bars along the bottom, and Visits for height.", [("Day", "Day"), ("Visits", "Visits")], target=code)'),
    "Teaching.assess": ("Keep optional external feedback separate from measured checks.", 'lesson.assess(stats["teaching"], reviewer=my_reviewer)'),
    "Teaching.outline": ("Return the expected stages and prompts in order.", "from showflow import Teaching\nprint(Teaching().outline())"),
    'Recorder.report': ('Combine interaction evidence, framing, privacy observations and visual checks. See [recording reports](features/verification.md#read-the-report).', 'report = rec.report()'),
    'Project.rerecord_scene': ('Record a replacement with a callback and insert its last scene in a new project. See [retakes](features/verification.md#record-a-replacement-scene).', 'updated = project.rerecord_scene(2, replacement, output="revised")'),
    'Recorder.verify': ('**Since 0.1.12.** Summarize each recorded action and its evidence in capture order.', 'report = rec.verify()'),
    'Recorder.wait_until_stable': ('**Since 0.1.12.** Wait for visual stillness. The timeout and quiet window use milliseconds. Region is a viewport rectangle in CSS pixels.', 'rec.wait_until_stable(timeout=3000, quiet=250)'),
    'Project.replace_scene': ('**Since 0.1.11.** Replace one capture scene in a new project. See [project editing](projects.md).', 'updated = project.replace_scene(2, "redo", output="updated")'),
    'Recorder.review': ('**Since 0.1.11.** Inspect the latest MP4 and optionally check expected text with Tesseract. See [Visual review](features/review.md).', 'report = rec.review()\nreport.save("review.html")'),
    'Recorder.validate': ('Return capture evidence after successful completion.', 'report = rec.validate()'),
    'Recorder.scroll_to': ('Scroll to a live target.', 'rec.scroll_to("css=h2 >> nth=1")'),
    'Recorder.expect_text': ('Require an exact text match in the viewport.', 'rec.expect_text("The Python Tutorial")'),
    'Recorder.export': ('Write an MP4. Browser projects accept [export options](#export) and return statistics. Native sessions accept only a destination and return a Path.', 'rec.export("demo.mp4")'),
    "Recorder.teaching_hint": ("Suggest a next step using the recorded stages and verified outcomes.", "print(rec.teaching_hint())"),
    "Teaching.next_step": ("Recommend the next teaching move based on completed stages and actual evidence.", 'lesson.next_step(["context", "prerequisites"], verified=False)'),
    'Recorder.open_editor': ('Open a disposable copy of a file and adjacent CSVs in VS Code. Use assets for an explicit sibling media selection. Pass window to share it with a named terminal.', 'rec.open_editor("app.py")'),
    'Recorder.open_terminal': ('Use window for a separate shell alongside a named editor. Integrated Bash requires an unnamed Linux editor. Use zsh on macOS 15+ or Bash or zsh on Linux. Returns None.', 'rec.open_terminal(shell="zsh")'),
    'Recorder.run': ('Run a trusted shell command. In a named integrated terminal, expect_files verifies new workspace files in Explorer after successful execution. In a named terminal a plain streamlit run app.py waits for http://127.0.0.1:8501. For a custom port, wait_for_url verifies the printed local URL and listener. Returns CompletedProcess. Set check=False for an expected failure. Timeout is in seconds. In editor mode without a terminal, only launching Streamlit on the open file is supported and returns None.', 'result = rec.run("pwd")'),
    'Recorder.is_paired': ('True while a named editor and browser share the frame.', 'print(rec.is_paired)'),
    'Recorder.layout': ('Pair an active named VS Code editor with an open browser page. The editor takes 40–60% of the width. A successful pair returns `True`. If the views do not fit, `auto` returns `False` and `side-by-side` raises `ValueError`. Use `single` to expand either window. [Compare window layouts](visual/layouts.md).', 'rec.layout("side-by-side", windows=["code", "app"], ratio=0.5)'),
    'Recorder.append_code': ('Type one step at the end of a named VS Code file. Speech starts with the typing by default. Use a separate call per explanation and save after the final step.', 'rec.append_code("import pandas as pd\\n", narration="Import pandas.")'),
    'Recorder.replace': ('Replace a unique string during editor capture. Use a distinct alphanumeric ASCII replacement. Returns None.', 'rec.replace("22C55E", "3A8EEE")'),
    'Recorder.save_output': ('Copy a new file verified by expect_files before closing the named editor. The destination must be new.', 'rec.save_output("report.txt", "saved-report.txt")'),
    'Recorder.save': ('Save and verify the file. In split view supply ready_selector to wait for a new browser result. Returns None.', 'rec.save()'),
    'Recorder.switch_window': ('Focus an existing named browser, editor or terminal window without reloading and record its overview. Use ready_selector to wait for a visible target.', 'rec.switch_window("app")'),
    'Recorder.open': ('Use window to open a separate, named browser context. Omitting it navigates the current window. Navigate to a URL and capture the overview. In editor mode, open the local Streamlit server on port 8501 and return None.', 'rec.open("https://docs.python.org/3/")'),
    'Recorder.click': ('Click the matching target.', 'rec.click("Tutorial")'),
    'Recorder.hover': ('Move to the target without clicking.', 'rec.hover("Tutorial")'),
    'Recorder.show': ('Frame a target for reading without activating it.', 'rec.show("css=h1", hold=2)'),
    'Recorder.fill': ('Replace the field contents with a string. Password inputs are blocked.', 'rec.fill("css=input[name=q]", "pathlib")'),
    'Recorder.type': ('Type a string at the insertion point. Avoid sensitive data.', 'rec.type("css=input[name=q]", "pathlib")'),
    'Recorder.press': ('Send a Playwright key name to the target.', 'rec.press("css=input[name=q]", "Enter")'),
    'Recorder.scroll': ('Move up or down by a positive pixel amount. A target switches to scrolling to that element.', 'rec.scroll("down", 350)'),
    'Recorder.pause': ('Extend the current browser scene. Choose auto, static or live sampling.', 'rec.pause(1.5)'),
    'Recorder.explain': ('Drag across each visible phrase and synchronize its spoken explanation.', 'rec.explain([("enumerate", "Get a counter and a value.")], target="#enumerate")'),
    'Recorder.highlight': ('Select a literal text match. Scope the search with a CSS selector or locator.', 'rec.highlight("Python", target="h1")'),
    'Recorder.scene': ('Group native sync actions. Yields the page. Optional hold is 0.05–60 seconds.', 'with rec.scene(hold=1) as page:\n    page.goto("https://docs.python.org/3/")'),
    'Project.load': ('Return a Project from a name, directory or Project. Missing metadata raises FileNotFoundError.', 'project = Project.load("tutorial")'),
    'Project.export': ('Write an MP4 from stored frames. See [automatic correction](features/review.md#review-and-repair-a-recording). Returns [export](#export) statistics.', 'project.export("small.mp4", resolution="720p")'),
    'Caption.preview': ('Save a caption preview from a real MP4 frame at a timestamp in seconds.', 'Caption(theme="light").preview("demo.mp4", at=1, text="Review the chart", output="frame.png")'),
    'Caption.compare': ('Compare up to 12 themes on the same captured frame.', 'Caption().compare("demo.mp4", themes=["classic","light"], heading="Read the chart", output="compare.png")'),
    'Caption.apply': ('Overlay timed captions on a desktop MP4. Use manual starts in seconds or timing="auto" with an optional export report as evidence. Choose srt and/or vtt subtitles. Returns the output path.', 'Caption(enabled=True, style="lower-third").apply("desktop.mp4", "lesson.mp4", [{"start": 0, "caption": {"heading": "Explore the editor"}}])'),
    'Caption.options': ('Return a dictionary of renderer settings.', 'Caption(enabled=True).options()'),
    'Narration.from_config': ('Read a TOML file with a [tts] section and return a Narration object. Keyword overrides win.', 'voice = Narration.from_config("config.toml", speed=1.1)'),
    'Narration.validate': ('Return True or raise an error for missing local assets or invalid settings. Does not make a paid request.', 'voice.validate()'),
    'Narration.voices': ('Return a list of installed English Kokoro voice names.', 'Narration.voices()'),
    'Narration.clear_cache': ('Remove cached speech WAVs and release the stock engine. Returns None.', 'Narration.clear_cache()'),
    'Narration.preview': ('Synthesize a text string to WAV. Returns its Path. A hosted voice can incur charges.', 'voice.preview("Welcome", "welcome.wav")'),
    'Narration.compare': ('Generate WAVs for a sequence of voice IDs. Returns a mapping of IDs to Paths. Extra options configure Narration.', 'Narration.compare("Welcome", ["af_heart", "am_michael"])'),
    'Narration.estimate': ('Return preflight statistics without synthesizing speech. Supply a nonnegative rate per thousand characters to estimate cost.', 'voice.estimate("tutorial", price_per_thousand=0.1)'),
    'Agent.review': ('Check ordered observations for missing or unverified stages. See [review format](agents/skills.md#review-a-recording).', 'agent.review(plan, observed=[])'),
    'Agent.plan': ('Return a plan dictionary for a nonempty intent string without recording.', 'agent.plan("Tour the Python docs")'),
    'Agent.record': ('Record a goal to an MP4 path. Provide public HTTPS sources, an optional project name and export quality. For coding tasks use a verified lesson or planner. Returns export statistics.', 'agent.record("Tour Python docs", output="docs.mp4",\n             sources=["https://docs.python.org/3/"])'),
}


def signature(fn):
    args = fn.args
    if args.args and args.args[0].arg in ('self', 'cls'):
        args.args.pop(0)
    return fn.name + '(' + ast.unparse(args) + ')'


sections = {
    'recorder': ('Recorder sessions', ['record', 'Recorder', 'capabilities', 'Teaching']),
    'project': ('Projects and export', ['Project', 'export']),
    'settings': ('Appearance and sound', ['Browser', 'Camera', 'Cursor', 'Caption', 'Audio', 'Privacy']),
    'narration': ('Speech synthesis', ['Narration']),
    'capture': ('Direct capture', ['record_page', 'async_record_page', 'record_desktop', 'mac_windows', 'prepare_playback', 'replace_agent_cursor', 'export_hyperframes', 'redact_video', 'preflight']),
    'agent': ('Python automation', ['Agent', 'AgentBrowser', 'BrowserWorker', 'BrowserAdapter', 'benchmark_browser']),
}
index = out
entries = {}
for module, names in pages.items():
    tree = ast.parse((root / 'src/showflow' / f'{module}.py').read_text(encoding='utf-8'))
    for name, description in names.items():
        node = next(n for n in tree.body if getattr(n, 'name', None) == name)
        out = entries[name] = ['## ' + name, description]
        functions = [f for f in node.body if isinstance(f, ast.FunctionDef)] if isinstance(node, ast.ClassDef) else []
        init = next((f for f in functions if f.name == '__init__'), None)
        if init or not isinstance(node, ast.ClassDef):
            sig = signature(init or node).replace('__init__', name)
            out.append(f'```text\n{sig}\n```')
        fields = [ast.unparse(n) for n in node.body if isinstance(n, ast.AnnAssign)
                  and not n.target.id.startswith('_')]
        if fields:
            out.append('### ' + name + ' fields\n\n```text\n' + '\n'.join(fields) + '\n```')
        out.append(guides[name])
        for fn in functions:
            if fn.name.startswith('_'):
                continue
            key = name + '.' + fn.name
            summary, example = methods[key]
            sig = fn.name if any(ast.unparse(d) == 'property' for d in fn.decorator_list) else signature(fn)
            out.extend(['### ' + key, '`' + sig + '`', summary,
                        f'```python\n{example}\n```'])
        out.append(f'[View source](https://github.com/dataprofessor/showflow/blob/master/src/showflow/{module}.py#L{node.lineno})')


# Preserve the original /reference/#method bookmarks as visible index links.
directory = root / 'docs/api'
directory.mkdir(exist_ok=True)
paths = {name.lower(): slug for slug, (_, names) in sections.items() for name in names}
assert set(paths) == {name.lower() for name in entries}


def api_link(match):
    anchor = match[1]
    return f']({paths[anchor]}.md#{anchor})'


for slug, (title, names) in sections.items():
    index.append(f'## [{title}](api/{slug}.md)')
    blocks = ['# ' + title, '[API overview](../reference.md) · [Installation](../GETTING_STARTED.md#install-showflow)']
    for name in names:
        blocks.extend(entries[name])
        headings = re.findall(r'^##+ (.+)$', '\n'.join(entries[name]), re.M)
        links = []
        for heading in headings:
            anchor = heading.lower().replace('.', '').replace(' ', '-')
            links.append(f'<span id="{anchor}"></span>[{heading}](api/{slug}.md#{anchor})')
        index.append(' · '.join(links))
    page = '\n\n'.join(blocks) + '\n'
    page = re.sub(r'\]\(#(\w+)\)', api_link, page)
    page = re.sub(r'\]\((features/|tutorials/|visual/|agents/|projects.md|desktop-setup.md|GETTING_STARTED.md)', r'](../\1', page)
    (directory / f'{slug}.md').write_text(page, encoding='utf-8')

(root / 'docs/reference.md').write_text('\n\n'.join(index) + '\n', encoding='utf-8')
