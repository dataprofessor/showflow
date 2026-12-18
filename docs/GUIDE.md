# Showflow

Turn workflows into walkthroughs. Record browser actions with Python, then export editable projects as videos with optional captions and narration.

Moving from v0.1.5? Change Python imports from `recorder` to `showflow` and CLI commands to `showflow`. Existing projects, credential paths and voice caches remain compatible.

Run the command examples from the repository root after installation. Since the move to `src/`, use `showflow record` in place of `python record.py`, and likewise for the other commands.

## Install the Python API

Follow the [installation instructions](GETTING_STARTED.md#installation) for Python 3.11–3.13, FFmpeg and virtual environment setup. From a checkout, install with `python -m pip install .`. Alternatively download the distributions artifact from a successful GitHub Actions Checks run and install the extracted wheel with `python -m pip install showflow-0.1.9-py3-none-any.whl`.

```sh
python -m playwright install chromium
showflow --version
showflow doctor
```

For optional Kokoro narration, download the local voice files.

```sh
showflow download
showflow voices
```

Skip the voice download for silent, hosted or WAV-only projects. Piper has a separate `piper` extra. Desktop recording has separate Linux requirements below. The Python API and CLI commands share the same capture format.

## Reuse an existing capture

To render three versions from a saved project containing narration lines, run the following after `showflow download`. No site actions are replayed.

```python
from showflow import Project, Narration

project = Project.load("streamlit")
project.export("silent.mp4", resolution="1080p")
for voice in ("af_heart", "am_michael"):
    project.export(f"{voice}.mp4", narration=Narration(voice=voice), pacing="adaptive")
```

Use `pacing="original"` (the default) or `"reading"` to keep reading time. Adaptive mode trims the still end of narrated scenes to about 0.85 seconds before allowing time for speech. Compact mode trims automatic holds to about 0.35 seconds even without speech. Both preserve explicit holds recorded from 0.1.9, timeline holds, typing and click sounds. For older projects only static tails of show and scroll scenes are candidates. Check `scene_timing` in the export JSON for actual durations. Preflight reports recorded automatic holds in seconds without generating speech.

Use `Caption(enabled=True, opacity=0.5, badge_color="#3A8EEE")` for a half-opaque background and Data Professor blue. Transparency is one minus opacity.

## Capture once and export twice

Narration is off by default for Recorder, Project, export and Agent. Scene narration is saved in the project for later use. Default exports skip speech generation and retain keyboard and click settings. Pass `narration=True` for Kokoro or `narration=Narration(...)` to customize speech.

This example uses a local demo page. Choose a new project name for each capture. The recorder leaves existing projects untouched.

```python
from showflow import Recorder, Browser, Camera, Cursor, Caption, Audio, Narration, Project, export

with Recorder(
    project="chart",
    resolution="4k", fps=60,
    browser=Browser(name="chrome", os="macos", theme="light", zoom=1.0),
    cursor=Cursor(speed=0.5, movement="natural"),
    camera=Camera(mode="smart", max_zoom=1.4),
    captions=Caption(enabled=True, position="bottom-center"),
    audio=Audio(keyboard=True, keyboard_volume=0.65),
) as rec:
    rec.page.set_content("""
        <main style="font:32px sans-serif;margin:10%">
          <h1>Daily visits</h1>
          <pre>st.bar_chart(visits)</pre>
          <button style="font-size:28px" onclick="this.textContent='Done'">Run</button>
        </main>
    """)
    rec.show("Daily visits", caption="Daily visits",
             narration="Let's make a chart of daily visits.")
    rec.highlight("st.bar_chart", caption="Choose the chart function",
                  narration="This function draws a bar chart.")
    rec.click("Run", caption="Run the example", narration="Let's run it.")

project = Project.load("chart")
project.export("draft.mp4", captions=False, quality="draft")

# Optional second export after running showflow download
voice = Narration(voice="am_michael", speed=1.02)
print(voice.estimate(project))
export(project, "tutorial.mp4", narration=voice)
```

For a live site, use `rec.open("https://docs.streamlit.io", caption="Streamlit documentation")`. Use exact visible text, a Playwright locator or an explicit selector like `css=input[name=q]`. Methods include click, hover, fill, type, press, show, highlight, scroll(direction="down", amount=500) and scroll(target=locator). For repeated code snippets pass a specific containing locator to highlight. Strings supplied as narration become text entries. You can also supply a scene dictionary with text or a relative file and an optional offset. Store WAVs inside the narration script folder.

The public API defaults to 4K, 60 fps, a light Chrome frame, macOS appearance, natural pointer speed 0.5, smart camera, keyboard sounds and hidden captions. Chrome and Safari are visual frames over Chromium. An attached page retains its existing color scheme. Choose 1080p and 30 fps for faster capture. Export supports source, 1080p, 720p and vertical. A 4K export requires a 4K source. Draft renders at 720p30. Setting an output fps changes presentation cadence, it cannot restore motion absent from the source. Use quality="fast", "balanced" or "quality" for regular exports.

Use rec.export("out.mp4") as the last call inside the context, or export from rec.project afterward. Edit chart.project/narration.json before the next narrated export. Timeline, audio and styling edits apply on the next export. Capture assets and scripts can contain private material. Keep the project directory private.

## Caption container opacity

Use `project.export("lesson.mp4", captions=True, caption_opacity=0.70)` to change just the container opacity while preserving the saved font, position, text and badge styling. For new recordings use `Caption(enabled=True, opacity="70%")`. Zero is transparent and one is opaque. Opacity takes precedence over transparency. The default caption container opacity is 50%. Scene-specific transparency overrides still apply. Blur scales with the square of container opacity and disappears at zero. The recorder selects light or dark text using the estimated brightness after blending. Pass `caption_blur=0` to keep the underlying content sharp at every opacity.

## Bring a Playwright page

```python
from playwright.sync_api import sync_playwright
from showflow import Recorder, Narration

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    with Recorder(page=page, project="existing") as rec:
        with rec.scene(caption="Visit the docs", narration="Let's explore the docs."):
            page.goto("https://docs.streamlit.io", wait_until="domcontentloaded")
        # Use another scene for each independent Playwright gesture.
        # For precise animated clicks, use rec.click(page.get_by_role(...)).
    browser.close()

rec.export("docs.mp4", narration=Narration())
```

The sync scene adapter temporarily resizes a fixed viewport and applies page zoom. It captures screen changes via Playwright screencast. It can interpolate the pointer between observed endpoints on the same page. Native calls that navigate or perform several gestures in one block may lose intermediate cursor positions. Use the recorder methods for event-specific timing, highlights and keyboard audio. The lower-level sync and async helpers remain available for silent capture.

## Narration and credentials

```python
from showflow import Narration, export

voice = Narration(provider="kokoro", voice="af_heart",
                  pronunciation={"st.bar_chart": "Streamlit bar chart"})
voice.preview("Try st.bar_chart.", output="example.wav")
Narration.compare(text="Let's get started.", voices=["af_heart", "am_michael"])
# Use a different scene script without overwriting the original.
voice = Narration(script="revised.json", voice="am_michael")
export("chart", "revised.mp4", narration=voice)
```

For optional hosted speech, use `showflow configure` to enter masked credentials in a private plaintext ~/.recorder/.env file, or set environment variables. See the provider table below. Environment values take priority. Use Narration(credentials=path) to choose a different file. Only KEY=value entries for the three known provider variables and comments are supported. POSIX permissions are 700 on the directory and 600 on the file. Keep keys outside recording projects. Narration.validate() checks credential presence and ID syntax locally. It does not authenticate against a hosted account.

```python
from showflow import Narration, export

voice = Narration(provider="assemblyai", voice="aai-montgomery",
                  speed=1.05, cache=True, persistent=False)
voice.validate()
print(voice.estimate("chart"))  # No requests. Optional price_per_thousand uses your rate.
# The next call sends narration text to the provider and may incur charges.
export("chart", "hosted.mp4", narration=voice)
```

Preflight counts distinct lines and Unicode characters before any persistent cache hits. Actual bills depend on the provider. It checks the script, WAVs, timing and hosted settings, without rendering video or checking remote quotas. Normal rendering reuses matching text within an export. Persistent caching is optional for hosted voices only, stores raw audio under ~/.recorder/speech-cache and evicts older files above 512 MiB. Use `showflow clear-cache` to remove cached speech. Narration.clear_cache() also releases the in-process Kokoro model. Set cache=False to synthesize repeated lines separately. Generated WAVs, scenes and preview files remain until removed.

You can opt into ~/.recorder/config.toml with `Narration.from_config()`. No automatic config discovery changes the default provider.

```toml
[tts]
provider = "kokoro"
voice = "af_heart"
speed = 1.0
volume = 1.0
```

## Intent and agent tools

```python
from showflow import Agent, Narration

agent = Agent(narration=Narration(voice="am_michael"))
agent.record(intent="Tour the installation documentation",
             sources=["https://docs.streamlit.io/get-started/installation"],
             output="installation.mp4")
```

The built-in documentation route is read-only. It ranks visible headings by intent, checks passages separately and records up to three sections. Supply canonical public HTTPS links. A trusted Python planner can use the live page for more involved tasks. The recorder includes no hosted language model. The planner receives the following keyword arguments.

```python
def direct(*, intent, sources, recorder, tools, docs):
    recorder.open(sources[0], caption="Overview", narration="Let's take a look.")
    print(tools.scan("Install"))
    # Choose a live locator, then call recorder.click(locator, ...).
    # docs(url, query, component) looks up an official passage off camera.

agent = Agent(planner=direct)
```

For the included CSV chart lesson on Linux, prepare native VS Code and Xvfb as described below. Create a virtual environment with the example dependencies. Set RECORDER_LESSON_ENV or pass env explicitly. The workflow checks the sample app, shows the code and terminal command, then launches Streamlit. It does not install packages on camera. Use a reviewed lesson for different app code.

```python
from showflow import Agent, Narration

agent = Agent(env=".lesson-env", narration=Narration(voice="am_michael"))
agent.record(intent="Create a Streamlit CSV bar chart in VS Code",
             sources=["https://docs.streamlit.io"], output="lesson.mp4")
```

For a custom verified lesson, supply lesson={"root": folder, "plan": plan_json, "verification": report_json}. The desktop route uses the lesson references.json for citations, checks source hosts and only runs trusted, verified files. The archive includes the example and setup scripts. The wheel expects desktop binaries separately. Run the JSON-lines tools below for an external agent supervising each action.

## Legacy scripts


Run a JSON plan in a fresh Chromium context and export a 1080p MP4 at 60 fps. The included seven-step plan visits the public Streamlit docs. The recorder requires no LLM. Supply steps in JSON or as a plain-text walkthrough.

## Record an existing Playwright page

Use Playwright Python 1.62 and FFmpeg. Wrap part of a live script without replacing its navigation, locators or assertions. Keep the page open and its viewport fixed until the block exits.

```python
from playwright_record import record_page

with record_page(page, "form.mp4", show_actions=True):
    page.get_by_label("Name").fill("Ada")
    page.get_by_role("button", name="Preview").click()
    page.get_by_text("Welcome, Ada").wait_for()
```

For async scripts, use `async with async_record_page(page, "form.mp4"):` from the same module. Both yield the supplied page and leave browser ownership with the caller. A successful block writes a silent, real-time MP4 at the initial page resolution and 60 fps (or pass fps=30). Capture covers a single page. The actual number of distinct frames depends on the browser. Playwright's action annotations and animated pointer are off by default. Check for sensitive content before enabling them. Use recording plans for the custom cursor, camera, keyboard sounds, captions and editable projects.

## Streamlit app framing

The Streamlit app surface in `tutorial.py record` defaults to 150% magnification. Use `--app-zoom 125%` or set `recording.app_zoom` in a preferences file. Use 100% to restore the original size. The app uses a smaller CSS viewport and higher device pixel ratio. Chrome, the editor and the terminal keep their own scale. An explicit general zoom or first app scene zoom replaces the default. If both are set explicitly, the two factors multiply. A narrower viewport can trigger responsive layouts, so review wider dashboards before publishing.

## Optional narration

Record with a saved project, then add narration at export. Each key in the script is the original scene number in timeline.json. Omit any scene to leave it unvoiced. You can mix your own PCM WAV recordings with synthetic speech.

```json
{
  "1": {"file":"voice/intro.wav"},
  "2": {"text":"Replace the orange color code with blue, then save.", "offset":0.6}
}
```

Save this as voice.json with the audio files in the same folder or a subfolder. For WAV-only scripts, run:

```sh
showflow export Studio.project narrated.mp4 --narration voice.json
```

### Stock voices with Kokoro

Text narration defaults to Heart. No voice sample, account or API key is needed. Showflow includes the [Kokoro ONNX](https://pypi.org/project/kokoro-onnx/0.6.1/) runtime. Download the [model and voices](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) once. The downloader verifies SHA-256 checksums and saves about 115 MiB in ~/.recorder-kokoro. Set RECORDER_KOKORO_DIR to change this folder. Rendering, listing and auditioning work offline.

```sh
showflow stock-voice download
showflow stock-voice list
showflow stock-voice preview af_heart am_michael bf_emma bm_george --text "Let's build our first chart."
showflow export Studio.project narrated.mp4 --narration script.json --kokoro-voice af_heart
```

The preview command writes a WAV per voice in voice-previews/. The 28 English voices include American (af, am) and British (bf, bm) options. Use --rate for previews and --voice-rate for exports. A minimal script.json is `{"1":{"text":"Let's build our first chart."}}`. Missing models cause an error. No background downloads or automatic voice substitutions occur.

### Piper alternative

To use Piper instead, install the optional [Piper](https://github.com/OHF-Voice/piper1-gpl) CLI in your Python environment and download a voice once. Check the model card and license before distribution. Keep the ONNX model and its .onnx.json configuration together.

```sh
python -m pip install piper-tts==1.4.2
python -m piper.download_voices en_US-lessac-medium
showflow export Studio.project narrated.mp4 --narration voice.json --voice-model en_US-lessac-medium.onnx --voice-rate 1.0
```

Speech is generated locally. The optional rate ranges from 0.5 to 2 and affects only synthesized speech. Use --voice-volume from 0 to 1 (default 1) and --keyboard-volume from 0 to 1 (default 0.65). Voice volume 0 skips narration and its extra holds.

Speech begins 0.18 seconds into each scene unless you set an offset in seconds. The exporter extends the last frame as needed to leave 0.28 seconds after the voice ends. It accounts for title cards, scene order and transitions, keeps speech at its recorded speed, and lowers keyboard sounds during each clip. Captions and spoken wording are independent.

### Hosted text to speech

Kokoro remains the default. Select a hosted provider explicitly at export and use showflow configure or set its API key in the process environment. Keep secrets out of the script, project and command line. Each uncached narration line sends its text and synthesis settings to the chosen provider and may incur charges. WAV entries remain local. Voice volume zero skips speech requests. Provider errors stop the export without retries or substitution.

| Provider | API key variable | Voice ID | Default model |
| --- | --- | --- | --- |
| [Fish Audio](https://docs.fish.audio/api-reference/endpoint/openapi-v1/text-to-speech) | FISH_API_KEY | Fish reference ID | s3-pro |
| [AssemblyAI](https://www.assemblyai.com/docs/tts/api-reference/http-api/create-speech) (US endpoint) | ASSEMBLYAI_API_KEY | aai-montgomery or another supported voice | Provider default |
| [ElevenLabs](https://elevenlabs.io/docs/api-reference/text-to-speech/convert) | ELEVENLABS_API_KEY | ElevenLabs voice ID | eleven_multilingual_v2 |

Choose one command. Replace the example voice IDs with IDs available to your account.

```sh
showflow export Studio.project narrated.mp4 --narration voice.json --tts fish --voice YOUR_FISH_REFERENCE_ID
showflow export Studio.project narrated.mp4 --narration voice.json --tts assemblyai --voice aai-montgomery
showflow export Studio.project narrated.mp4 --narration voice.json --tts elevenlabs --voice JBFqnCBsd6RMkjVDRZzb
```

Use `--tts-model` to override a hosted model. Hosted speed changes use FFmpeg locally via `--voice-rate`. The Python equivalent is

```python
from pathlib import Path
from export import export

export(Path("Studio.project"), Path("narrated.mp4"),
       voice_script=Path("voice.json"), tts="assemblyai",
       voice="aai-montgomery", tts_model="assemblyai-tts-1-1", voice_rate=1.02)
```

For Kokoro, `--voice` and `voice=` also accept stock names. The original `--kokoro-voice` and `kokoro_voice=` options remain available. A local Piper model still selects Piper automatically.

## Keyboard sound

The recorder synthesizes press and release sounds locally. The mixer varies samples and volume within six families and adjusts release timing to the typing pace. Browser `type` and `press`, VS Code edits and saves, and terminal commands generate sound. Instant browser `fill` is silent. Long editor insertions sound like a single paste shortcut.

Use `--keyboard-volume 0.65` (default) on record.py, agent.py, tutorial.py record or export.py. The range is 0 to 1. Set it to 0 to mute. Plans and the recording profile accept `keyboard_volume`. Projects retain per-scene timing and sound families, so you can adjust the mix offline. Older timelines without `keystrokes` remain silent. Keep the keys directory alongside keysound.py.

```sh
showflow export Studio.project quieter.mp4 --keyboard-volume 0.35
```

## Planning and recording a coding tutorial

The supervising agent interprets the goal, reviews official sources and selects targets. The planner suggests a sequence, topics and success checks using simple rules. A matching CSV to Streamlit goal also gets a complete example. For other goals the agent supplies the relevant files, selectors and citations or uses the live browser tools. No external model service is required by the scripts.

### Where to record

- Open an existing `.ipynb` in [Google Colab](https://research.google.com/colaboratory/faq.html). The agent accepts accessible Colab URLs or public GitHub notebook links. For local files, obtain an accessible link or explicit permission before uploading. Verification with nbclient happens off camera and makes no claim of execution on a Colab runtime.
- Explain a Streamlit app's Python file in VS Code. Keep the same editor open while launching the verified app in the [integrated terminal](https://code.visualstudio.com/docs/terminal/basics) with a [Bash profile](https://code.visualstudio.com/docs/terminal/profiles). Show the running app in Chromium after the server responds. CSV input alone does not add a notebook scene.
- In a mixed lesson, set the notebook scene's `url` to its accessible Colab or public GitHub link and choose a target from the actual Colab page. The notebook is never copied into the VS Code workspace. Use the live agent for a standalone notebook.

```sh
showflow agent "Walk through this notebook" \
  --url https://github.com/googlecolab/colabtools/blob/main/notebooks/colab-github-demo.ipynb \
  --output renders/Colab
```

The Streamlit workflow defaults to Microsoft Visual Studio Code desktop on Linux x86-64. The recorder starts a fresh [VS Code profile](https://code.visualstudio.com/docs/configure/command-line) and a private Xvfb display. It captures the application's Electron workbench through [Playwright](https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp). The native editor and Bash scenes use the full frame. The workbench is rendered at 150% for legible menus, Outline and Timeline. The code stays at an effective 24 pixels per 1080p frame. When the lesson includes Bash, the panel stays open below the editor. The cursor moves to the prompt and clicks it, the recorder checks keyboard focus, then types the command and checks the visible text before pressing Enter. Editor and terminal scenes share a window and never fade between them. Only browser scenes get the configured browser toolbar. With the Mac appearance and at least 36 design pixels of padding, the recorder styles the temporary VS Code window with traffic lights and adds an app-specific desktop menu. The status icons are simulated and the clock shows the capture start time. The underlying application is VS Code for Linux. Ubuntu keeps its native controls. Mac tutorials default to the bundled `tide` wallpaper. Set `background` in the recording profile to override it.

The cursor follows a gently asymmetric arc with less curvature for short trips. Word boundaries and punctuation slow the typing rhythm. Smart framing holds the full editor for wide rows, keeps the camera continuous within an app, and eases into small chart targets that have a tooltip. A window switch resets the framing before the next app takes focus.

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

Edit src/showflow/recorder-profile.json to persist project defaults or pass --preferences my-profile.json to agent.py, tutorial.py plan and tutorial.py record. An override can contain only the values you want to change, for example `{"audience":"New Python users","recording":{"pace":"guided","theme":"light"},"auto_correct":true}`. Explicit agent flags take precedence. The underlying record.py defaults are unchanged.

When QA and auto_correct are enabled, the recorder examines the timeline and samples the rendered video. It can try a different caption position or contrast, reduce zoom, or add reading time. It renders at most one offline candidate from the project and accepts it only when flags decrease with no new flags. The original remains available. Review the selected path and remaining issues in the corrections JSON. To run this pass independently, use `showflow repair renders/CSV-Lesson/Streamlit.mp4` with the corresponding project and QA files. Review key frames manually because these checks are heuristic.

## Intent-led recording

Give the supervising agent the outcome, for example “Show how to install Streamlit locally and check that it works.” The agent chooses the route, actions, captions and success checks. The recorder exposes live browser tools and automatic pacing. The Python package has no embedded language model. Running agent.py alone waits for an agent or JSON commands on stdin.

```sh
showflow agent "Show how to install Streamlit locally and check that it works" \
  --url https://docs.streamlit.io/ --output renders/Setup
```

See AGENTS.md for the decision loop and examples. A URL in the intent is also accepted. The default is an editable 4K 60fps Data Professor project with review. Use `--draft` to capture at 1080p 30fps, `--no-captions` or `--no-qa` as needed. A draft cannot regain source resolution through export. Use a new capture for native 4K.

The session accepts one JSON command per line. Find, observe, read, screenshot and check do not add scenes. The time an agent spends thinking stays out of the MP4. A recorded action invalidates earlier reference IDs. A pre-dispatch retry leaves the scene list unchanged. Each success updates the accepted plan, which can be replayed using record.py on a compatible page. Saved CSS selectors depend on the layout. Inspect a changed page before replaying. A replay executes actions again. Use export.py to edit footage without browser interactions.

### Official documentation and scene sources

The supervising agent chooses the official guide and API reference for each task, checks the target version and follows the relevant procedure. The `docs` tool opens a separate browser context without the recording session's cookies. Use a public HTTPS URL with no credentials or query parameters. Omit the query field to list headings and links, or provide an exact passage to retrieve a source ID. The optional version field is supplied by the agent. See AGENTS.md for the full workflow.

In agent.py sessions, commands and code marked with backticks must appear in a retrieved passage before dispatch. An adapted example needs explicit source IDs and a written adaptation note. Set `"technical": true` and include `"sources": [1,2]` for technical explanations without code. Literal matching cannot determine whether a source is authoritative, whether a claim follows from it or whether a command will run. The supervising agent checks those separately. Avoid quoting private pages or secrets.

Citations travel with the accepted plan and editable timeline. When sources are present, recording and export write a .sources.json file next to the video with URLs, excerpts, retrieval dates, matches and adaptation notes. A changed caption sets caption_changed to true for review. Replays and offline exports preserve the original evidence without fetching it again. Recheck the official pages when changing versions, examples or claims. Legacy plans without sources continue to work.

### Automatic pacing

Agent sessions and line-based instructions default to `--pace natural`. Choose `brisk` for short demos or `guided` for slower explanations. Existing JSON recordings keep their previous fixed timing unless you set `"pace": "natural"` or pass the flag. Explicit hold and lead values take priority, as does an optional Pause instruction. The recorder budgets time for reading captions, commands, code lines and new pages, crediting the time already spent on motion. Reading holds use the video timeline. The bounded page-settling check runs separately. The recording JSON reports the lead, hold and reason per step.

## Quick start

Tested on Linux with Python 3.12, Chromium, FFmpeg with libx264 and drawtext, ffprobe and the bundled DejaVu fonts. On Debian install the system packages ffmpeg and fonts-dejavu-core. If Chromium is already on PATH as chromium, skip the browser installation below.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -e .
python -m playwright install chromium
showflow record examples/plans/streamlit.json
python -m unittest discover -s tests
```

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

## Data Professor preset and smart camera

```sh
showflow record examples/plans/streamlit.json renders/Tour --preset dataprofessor --project
showflow export renders/Tour/Tour.project renders/Tour/draft.mp4 --draft
showflow export renders/Tour/Tour.project renders/Tour/final.mp4 --workers 2
```

You can also put `"preset": "dataprofessor"` in the JSON plan. This preset selects 4K at 60 fps, dark Chrome with macOS styling, cursor speed 0.5, 6% browser padding, smart camera and Inter captions with 50% panel transparency, 12% text transparency, 2.5 px blur, 0.18 s fades and a #3A8EEE step badge. Each step needs a caption unless you pass `--no-captions`. Explicit plan settings take priority over preset defaults. CLI flags override the corresponding plan settings. Individual numeric step camera levels still take priority during capture.

Use `--camera smart` on record.py or export.py. New captures store normalized element bounds, interaction times, cursor state and panel checks in the timeline. The camera frames buttons, code blocks or the enclosing form, holds nearby targets at the same focus and waits for scrolling to finish before reframing. It uses a gentle 1.14× close-up when the target fits, otherwise retaining a full view. For a recorded reach, the camera uses the arrival time to plan its ramp and starts up to 280 ms before the first movement. A dead zone keeps the prior focus when a nearby target and its tooltip fit with room to spare. Wide editor and terminal targets keep their surroundings visible. The camera returns to full width at app switches and at the end.

On layered recordings the renderer projects the pointer hotspot through the camera transform on every frame, then composites the original cursor sprite. Its size stays constant during camera moves, even on a stationary hover. Use `--cursor-size` to change the size independently. Earlier layered projects fall back to the cursor track. Classic plans with forms use an offline pass on the captured frames for smart framing. Only `--project` keeps the editable capture.

### Caption placement and review

`--caption-align auto` prefers bottom center, uses top center when the target would be obscured and keeps the previous position on a tie. The caption fades between positions at scene boundaries. Set a fixed alignment to override it. The Data Professor preset enables automatic placement and `--qa`. Use `--no-qa` to skip the review.

The offline review produces a self-contained .qa.html file with timestamped screenshots and a .qa.json file with scene details. It inspects frame counts, camera movement, cursor jumps, panel and cursor mismatches, potential target clipping, layout shifts, caption overlap and contrast, loading indicators and nearly blank frames. These are heuristics. QA examines a reduced-resolution luminance grid for each decoded frame, including switches, and checks presentation timestamps. The JSON report lists `frames_checked` and timestamped `alerts`. Detailed checks for caption contrast and scene content run twice per second. Brief problems and text outside measured targets may be missed. A sparse or blank design can trigger a warning. Some checks require the new capture metadata or a separate cursor track. The export timing excludes QA time. Recording totals include it.

### Optional presentation effects

```sh
showflow export renders/Tour/Tour.project renders/Tour/styled.mp4 \
  --clicks --spotlight --shortcuts --cursor-size 1.2 --watermark 'Data Professor' \
  --intro 'Streamlit essentials' --outro 'Try it yourself' \
  --browser-padding 6% --background '#143561,#583E93'
```

The same switches work with record.py. Use underscore names in JSON plans. All these effects are off by default. Clicks pulse at the recorded pointer. Spotlight dims the surrounding page. A press step such as `Control+a` shows a fading shortcut label with `--shortcuts`. Titles are two seconds each. Watermark accepts custom text and defaults to Data Professor when the flag is used alone. Cursor size is a multiplier from 0.5 to 1.5. Set it at capture time for classic footage because the cursor is embedded. Automatic click, shortcut and spotlight overlays need new interaction metadata.

For a custom vertical gradient, supply two comma-separated hex colors. For a photograph use `--background-image path/to/photo.jpg`. The picture is center-cropped to cover the canvas. An image automatically enables padding when needed and is copied into saved projects. Avoid sharing private photos or captured pages in a project archive.

Use `--draft` on offline export for a fast 1280×720, 30 fps review copy. This overrides export resolution and profile, reduces 4K inputs before compositing, and skips a full-size master. Use regular export for final quality. `--workers 2` on either command allows two simultaneous scene encodes. The default is one to limit memory use. Additional workers can be slower on constrained machines.

The renderer composites repeated static frames once and restores their exact holds before encoding. It preserves cursor, camera, toolbar and caption changes. Offline exports reuse complete cached scenes, so editing a single caption normally only re-encodes that scene. Changes to the scene count, framing or global style can invalidate more scenes.

## Record once and export offline

```sh
showflow record examples/plans/streamlit-zoom.json renders/guide --os ubuntu --theme dark --project
showflow export renders/guide/guide.project renders/guide/preview.mp4 --resolution 720p
showflow export renders/guide/guide.project renders/guide/narrated.mp4 --captions --camera 1.18 --resolution 1080p
```

Use a new directory name for these examples. If the directory exists, use the numbered path printed at startup. Set `"project": true` in JSON for the same behavior. This option retains the source frames and takes extra disk space. The default remains a video and its recording reports. Only open trusted plans and projects. Even disabled scenes may contain private page contents and text typed into forms. Treat the project folder and cache as sensitive.

The .project folder contains the following files.

| File | Purpose |
| --- | --- |
| project.json | Capture metadata and references to the original frames. Leave unchanged. |
| capture/ | Unique JPEG frames, PNG toolbars and optional pointer sprites. |
| timeline.json | Editable scene order, captions, pacing and camera zoom. |
| editor.html | Local timeline editor. Open it in a browser and select timeline.json. |
| cache/ | Encoded scenes. Safe to clear when the renderer is idle. |

To make an edit, load the original MP4 in the editor for reference. Change the scene order, inclusion, captions, playback speed (0.25–4×), extra final hold (0–60 seconds) or camera zoom (1–3×). Download the edited timeline and supply its path when exporting. The reference video itself stays unchanged until export. You can also edit timeline.json directly.

```sh
showflow export renders/guide/guide.project renders/guide/edited.mp4 --timeline edited.json --captions
```

- Offline export requires Python, Pillow, FFmpeg and the bundled DejaVu fonts. It never launches Chromium or repeats browser actions. The original fps is preserved except in draft mode. The output MP4 and matching reports can overwrite existing files.
- Use `--resolution source` (default), `720p`, `1080p` or `vertical` (1080 × 1920, padded). At the captured frame rate, 1080p and 720p render without a source-resolution intermediate MP4. 720p uses an in-filter resize from the 1080p canvas. Vertical and frame-rate conversions still use an intermediate file. Repeated exports can reuse unchanged source scenes. The .export.json report includes timing and cache hits. For local cache reuse keep the same encoder and profile.
- Use `--camera 1.25` for one continuous move over the whole export. It eases in once, stays at the selected scale across edits and eases out at the end. Omit this flag to follow the timeline. The focal point stays centered horizontally and 40% down the page. This magnifies the footage and can crop the edges. Page zoom during capture changes layout. Use `--no-frame` to remove the toolbar. Captions overlay the page at its original size. If a legacy capture reserved space for a caption strip, or the toolbar is removed during a captioned export, the image is enlarged and cropped at the sides to fill the available height.
- Click, hover and scroll plans use separate pointer layers by default when saved with --project. Change the pointer at export with `--cursor mac`, `ubuntu` or `none`. New form, drag and streamed recordings also store a separate pointer when the plan enables smart or numeric camera movement. Older captures with a baked-in cursor and explicit shake demonstrations retain the original cursor. A different site theme, OS frame style, browser type or page layout needs a new recording.
- `--cursor-style auto` follows the selected OS during capture. The Ubuntu-style arrow, hand and text cursor are custom SVG approximations. Other special shapes are shared. Override with `mac` or `ubuntu`. Chrome simulates a 300 ms spinner and stop icon at navigation cuts. Set `"loading": false` to disable.
- `--scroll-style trackpad` gives a long coast, `smooth` uses symmetric easing and `wheel` simulates stepped input. Scroll actions use the nearest visible vertical scroll container. Scroll its parent into view first if needed. Use `--typing-speed 65` for variable typing in approximate words per minute. Per-step delay_ms takes precedence. JSON options are cursor_style, scroll_style and typing_speed.

## Plain-text walkthroughs

```sh
showflow instructions examples/plans/walkthrough.txt
showflow record examples/plans/walkthrough.txt --project
```

The first command prints the JSON plan without opening a browser. The second runs it. Start with Open and an HTTP(S) URL. Put one instruction on each subsequent line. Quoted names are exact visible text or accessible names. Supported instructions include the following.

```text
Open https://example.org/
Expect heading "Welcome"
Click link "Search"
Type "apples" into "Query"
Click button "Find"
Expect "Search results"
Scroll to heading "Details"
Caption Read the details.
```

Hover over and Fill are also supported. Use an optional role of link, button, heading, textbox or checkbox before the quoted name. Expect checks visibility after the preceding action or waits for initial readiness. Pause sets the preceding hold. Names must be unambiguous. Unsupported lines fail during parsing. This is a fixed command grammar. For complex selectors and checks use a JSON plan.

## Render folders

With no output argument, the recorder creates `renders/streamlit/streamlit.mp4` relative to the working directory, using the plan filename as the project name. The timing report, cursor trace and optional review files stay beside the video. Repeat runs create sibling folders such as `streamlit-02`. Supply a directory as the second argument to name a project yourself. An explicit MP4 path keeps the original behavior and can overwrite files with the same stem.

## Theme and page zoom

```sh
showflow record examples/plans/streamlit.json renders/dark-tour --theme dark --zoom 115% --resolution 4k
showflow record examples/plans/streamlit.json --theme light --zoom 0.9
showflow record examples/plans/streamlit-zoom.json
```

Use `--theme system` (default), `light` or `dark`. The toolbar follows the preference. Pages that support the browser’s preferred color scheme can follow it too. Sites with a fixed palette or their own theme settings may look unchanged.

Page zoom defaults to 100% and ranges from 25% to 300%. Use 125%, 125 or 1.25 for the same result. The toolbar, cursor and output dimensions stay fixed. Zoom changes the page layout, so check target visibility at high settings.

In JSON, set `"theme": "dark"` and `"zoom": "115%"` at the top level. Command-line flags override these defaults. A step with its own `"zoom": "125%"` animates the CSS layout on the video clock. The next step returns to the recording default unless it specifies another zoom. Responsive pages can still reflow at layout breakpoints. A layout change already embedded in an old project requires a fresh capture to remove.

For a smooth close-up, keep one page zoom throughout the recording and use `"camera": 1.23` on the step you want to emphasize. See examples/plans/streamlit-zoom.json. The parallel renderer applies camera settings during recording. Classic recordings support these settings through an offline project export. Adjacent steps with the same camera level hold that framing. A new level eases directly from the last one. On the final step, the view returns to full width. Zoom ramps take up to 1.05 seconds per direction. Allow sufficient hold time for both ramps and reading.

For numeric camera levels the camera waits for a scroll to settle before moving. Set `"camera_delay": 0.5` to start half a second into a scene or adjust Zoom delay in the project editor. Short scenes reduce the delay and ramp duration to fit. The toolbar and caption stay fixed during a camera move.

Tests use a temporary localhost form. A failed action saves a diagnostic PNG if the page remains available.

## Browser appearance and captions

The defaults are a Chrome-style toolbar and no bottom captions. The 60 fps output and 0.5× cursor speed are unchanged.

```sh
showflow record examples/plans/streamlit.json chrome.mp4 --resolution 4k
showflow record examples/plans/streamlit.json safari.mp4 --browser-frame safari --resolution 4k
showflow record examples/plans/streamlit.json explained.mp4 --captions --caption-transparency 35%
showflow record examples/plans/streamlit.json page.mp4 --browser-frame none --no-captions
```

### Centered browser with a background

```sh
showflow record examples/plans/streamlit-zoom.json --browser-padding 6% --background aurora --captions --caption-position overlay --caption-align bottom-center
showflow export renders/guide/guide.project above.mp4 --captions --caption-position above --background mist
```

- `--browser-padding` centers the entire browser with rounded corners and a soft shadow. Use 0–30% of the canvas height or 0–324 pixels at 1080p (doubled at 4K). At 6%, the window fills about 88% of each dimension. The default is full screen.
- `--background` accepts `aurora` (default), `mist`, `midnight` or a solid hex color such as `'#253044'`. A background needs a nonzero margin to be visible.
- `--caption-position above` or `below` reserves space outside the browser. These modes default to 64 pixels of vertical padding at 1080p (about 6%) with a 60-pixel minimum. The caption background tightens to fit while the text stays the same size. With either mode, use `--caption-align left`, `center` or `right` to align to the window. Long captions stay inside the canvas. Contrast follows the background. Enable captions with `--captions`.
- The default `--caption-position overlay` keeps captions on the page. With `--caption-align bottom-center`, the caption sits inside the lower browser edge, leaving the entire background margin clear. Use `--browser-padding 0 --caption-position overlay` to remove a saved background on export.

Equivalent JSON plan settings are `"browser_padding": "6%"`, `"background": "aurora"`, `"caption_position": "overlay", "caption_align": "bottom-center"` and `"captions": true`. The layout is applied during rendering, so the page viewport and cursor coordinates stay unchanged. Saved projects allow new layout choices at export.

### Caption styling

Select a font for the caption and scene counter with `--caption-font inter` in record.py, demo.py or export.py. In a recording plan, set `"caption_font": "inter"` at the top level. Enable captions separately with `--captions`.

| Value | Typeface |
| --- | --- |
| dejavu | DejaVu Sans (default) |
| inter | Inter (bundled Latin subset) |
| ubuntu | Ubuntu Sans |
| serif | DejaVu Serif |
| mono | DejaVu Sans Mono |
| bold | DejaVu Sans Bold |

```sh
showflow record examples/plans/streamlit-zoom.json --captions --caption-font ubuntu --project
showflow export renders/streamlit-zoom/streamlit-zoom.project alternate.mp4 --captions --caption-font serif
```

The timeline editor includes a Caption font dropdown for each scene. Download its edited timeline and pass it to export.py with `--timeline edited.json --captions`. A scene choice overrides the saved project default. An explicit export flag overrides all scenes. Older projects can use the editor.html from this release. Text in backticks keeps its neutral DejaVu Sans Mono Bold styling. Wider fonts may require shorter captions.

Use `--caption-transparency 35%` or `--caption-transparency 0.35` in record.py, demo.py and export.py. In a JSON plan, set `"caption_transparency": 0.35`. Zero makes the background solid, 1 makes it invisible. The default background transparency is 50%, including the Data Professor preset, which uses a lighter 2.5 pixel blur. Set `--caption-text-transparency 12%` to let the backdrop show through the letters and inline code. This independent setting defaults to 12%. Use 0 for solid text. The JSON field is `caption_text_transparency`. It also works with agent.py, tutorial.py record and offline exports. The step counter uses white numbers on an opaque badge in both themes. Red (`#C82634`) is the default.

Use `--badge-color dataprofessor-blue` for `#3A8EEE`, sampled from [Data Professor’s channel artwork](https://github.com/dataprofessor/dataprofessor/blob/master/Twitter-Channel-Art.jpg). For custom colors use a quoted hex value such as `--badge-color '#174EA6'`. The JSON plan key is `"badge_color": "dataprofessor-blue"`. Saved projects keep the color unless you override it in export.py. Choose a shade that contrasts with white numerals. The setting does not turn captions on by itself.

### Frosted glass and transitions

With captions enabled, the recorder blurs the moving page inside the rounded caption area before drawing the text and badge. The first caption starts fully visible and the last stays visible through the final frame. At each step change the outgoing caption fades out, then the new one fades in. Short scenes limit each fade to a quarter of the scene.

- `--caption-blur 8` sets the Gaussian blur in 1080p pixels (0 to 32). The radius doubles at 4K. Use 0 for a clear backdrop.
- `--caption-fade 0.18` sets seconds per fade (0 to 2). Use 0 for instant changes.
- The defaults are 8 and 0.18. Both work with record.py, demo.py and export.py. JSON plans use `caption_blur` and `caption_fade`. Saved projects retain these settings. Earlier projects use the new defaults unless overridden.

For the Streamlit preview, use `--captions --caption-transparency 50% --caption-font inter --badge-color dataprofessor-blue --browser-padding 6%`. For the previous rendering style, add `--caption-blur 0 --caption-fade 0`.

Position the whole caption with `--caption-align` or the JSON setting `"caption_align": "top-left"`. Recording, demo and offline export support the same options.

| Placement | Left | Center | Right |
| --- | --- | --- | --- |
| Below the browser toolbar | `top-left` | `top-center` | `top-right` |
| Bottom of the page | `bottom-left` | `bottom-center` | `bottom-right` |

The original `left`, `center` (default) and `right` still select bottom positions. Insets are 28 pixels at 1080p and 56 pixels at 4K.

Wrap commands, filenames and code references in single backticks inside a caption to show them in DejaVu Sans Mono Bold. Code uses the same neutral white or charcoal color as the surrounding text. The backticks are formatting marks and do not appear in the video. Use the same syntax in JSON, plain-text Caption instructions or the timeline editor. This styling does not execute code.

```json
{"captions": true, "caption_align": "top-center", "steps": [
  {"action": "scroll", "target": "pre", "caption": "Run `pip install streamlit`, then `streamlit hello` to test it."}
]}
```

Set `"browser_frame": "chrome"`, `"safari"` or `"none"` and `"captions": true` or `false` at the top level of the plan. CLI options override these values. The demo supports the same browser and caption switches. Captions use a compact translucent background. The recorder samples the selected upper or lower part of the page at the beginning, midpoint and end of each scene. Dark pages get a light background with dark lettering. Light pages get a dark background with white lettering. Both use 30% background transparency (70% opacity) by default. The palette stays fixed within a scene and also adapts when exporting saved projects. In overlay mode the page extends behind the text, so important controls near the caption may be covered. With captions off, the full page remains visible. The no-frame, no-caption mode fills the entire canvas with the page.

The frames are drawn by toolbar.html in an isolated Chromium page and composited by FFmpeg. The recorder still controls Chromium. The toolbar controls are visual only. The Chrome style uses a 40-pixel tab row and 48-pixel navigation row based on a desktop Chromium session and the supplied Mac recording. It updates the active title, same-origin favicon when available, and address at navigation cuts. The single-tab Safari style uses a 52-pixel row, a centered site address and grouped controls modeled after [Apple’s Mac screenshot](https://www.apple.com/safari/). Both sizes double at 4K. These are approximations and cannot replicate native browser menus, extensions, account state or real user profiles.

### Browser OS appearance

Chrome tabs, address text and buttons default to 150% on new recordings. Use `--chrome-ui-scale 1.25` for 125% or `--chrome-ui-scale 1` for the original size in record.py, demo.py, agent.py or tutorial.py record. Plans use `"chrome_ui_scale": 1.5`. This reserves more height for Chrome while keeping page zoom, Safari and desktop scenes unchanged. Saved projects retain their captured toolbar.

Use `--os mac` (default) or `--os ubuntu` in record.py or demo.py. Set `"os": "ubuntu"` at the top level of a plan. The command line takes precedence. This changes the visual frame only. The host OS, Chromium engine, site fonts, keyboard behavior and cursor stay unchanged. With `--browser-frame none` the OS setting has no visible effect. Safari requires Mac.

```sh
showflow record examples/plans/streamlit-zoom.json --os ubuntu
showflow record examples/plans/streamlit.json --os ubuntu --theme dark --resolution 4k
showflow record examples/plans/streamlit.json --os mac --browser-frame safari
```

The Ubuntu Chrome frame approximates Ubuntu's Yaru desktop theme with right-aligned window controls and a neutral tab strip. It uses the unmodified Ubuntu Sans variable font from Canonical’s [fonts-ubuntu package](https://archive.ubuntu.com/ubuntu/pool/main/f/fonts-ubuntu/fonts-ubuntu_0.869+git20240321-0ubuntu1_all.deb), distributed under the [Ubuntu Font Licence](../src/showflow/fonts/Ubuntu-LICENSE.txt).

On Mac, both toolbar styles prefer the macOS system font (San Francisco). When unavailable, the recorder embeds a local Latin subset of [Inter](https://rsms.me/inter/) from @fontsource-variable/inter 5.3.2 under the [SIL Open Font License](../src/showflow/fonts/Inter-LICENSE.txt). Keep the fonts folder alongside toolbar.py. Other scripts fall back to fonts installed on the recording machine. Website typography remains under the site's control.

The address field omits credentials, query parameters and fragments. Paths, tab titles and page contents may still expose private data. Cursor traces use page coordinates. Add the toolbar height to the y coordinate when comparing them with video pixels.

## Writing plans

Copy examples/plans/streamlit.json and change url, ready (initial locator), and steps. Optional timeout_ms defaults to 25000. The sample's hide rule visually suppresses a cookie banner without accepting it. Remove it for a different site.

Each step needs action and target. Supply a short one-line caption only if captions are enabled. Use a Playwright selector or an exact accessible role and name. A minimal example step is

```json
{"action":"fill","target":{"role":"textbox","name":"Name"},"value":"Ada","caption":"Enter a name."}
```

- click activates the target. Use path for a resulting URL pathname and expect for a visible result locator.
- fill checks the entered value. press takes a Playwright key such as Enter.
- scroll animates the nearest scrollable panel or the main window to the target and verifies viewport intersection.
- from_path optionally checks the current pathname before acting. If a fallback locator is provided, it is tried after 1.6 seconds without a visible primary match. Avoid ambiguous selectors. A failed check after dispatch stops execution to avoid submitting twice.
- lead and hold set reading time in seconds before and after the action. These are edit durations, so the browser need not idle. The output cuts directly from the hovered target to its verified outcome. Add explicit scroll steps for visible motion. Use positive durations.

## Streaming and recovery

Use --stdin to replace the steps array with newline-delimited JSON actions. Close stdin to render. With --interactive the recorder also prints JSON observe events containing the current path, title and up to 120 DOM controls. Wait for each observe event before sending the next step. Other stdout lines are timing records. If a target is missing or from_path mismatches, an observe event includes a reason and local recovery screenshot path. Supply a replacement action. At EOF the recorder saves successful steps in OUTPUT.accepted.json for deterministic replay.

This is a local interface for a planner. No AI service, API key or automatic interpretation of prose is included. Only run trusted plans. Clicks and key presses have real effects. Use test data. Screenshots, accepted plans, controls, captions and videos may expose typed values or private page content.

## Measurements

Screencast JPEGs and explicit boundary screenshots go to a background worker. All frames are available to the editor. A separate review filter compares 96 by 60 grayscale thumbnails against the last selection, keeping mean absolute changes of at least 1.5 or a new incoming frame after two seconds. Use --review to retain selected JPEGs in a new OUTPUT.review directory. Small changes can be missed by this filter, so DOM checks drive verification. Temporary disk use grows with captured frames. Intended for short single-tab walkthroughs.

The JSON reports startup, target lookup, action (including dispatch and any navigation wait), verification, chapter boundaries, total browser time including cleanup and optional review export, and encoding time. Frame counts include boundary screenshots. Review counts measure local filtering, not token savings. A video can contain repeated frames during holds.

Inspired by [Freefall](https://github.com/walidboulanouar/freefall) and its [change gate](https://github.com/walidboulanouar/freefall/blob/main/src/freefall/capture/gate.py). The implementation uses Playwright Python Screencast and FFmpeg.

## Mac-style cursors

Run `showflow demo` from the project directory to generate cursor-demo.mp4 using a local photo library fixture. The sample uses no accounts or remote requests. Its Save button only changes the demo page.

The default overlay in cursor.js draws an outlined arrow, pointing hand and I-beam. It inspects the DOM under the mouse during motion and scrolling, and uses the page's native input caret during reading pauses. Clicks rely on the site's own focus and selection feedback. No click halo is added. To show individual keystrokes after clicking a field, use a step like

```json
{"action":"type","target":"input","value":"Coast","result":"Coast","delay_ms":150,"caption":"Search for a photo."}
```

This types at the current insertion point. The optional result checks the whole resulting input value. Use fill to replace the value at once. The pointers are custom approximations rendered in the page. They cover ordinary DOM elements, not browser chrome, native menus, custom canvas hit regions or cross-origin iframe contents. Site-specific caret styling and browser support for caret-animation can affect blinking.

## Cursor speed

The Natural default is 0.5. Lower values slow pointer travel. Try 0.35 for a deliberate walkthrough or 1 for brisk movement. Values from 0.05 to 5 are accepted. The multiplier applies to the new distance-based timing curve. A value of 1 does not exactly reproduce the old fixed-step recorder.

```sh
showflow demo --cursor-speed 0.35 --output slow.mp4
showflow record examples/plans/streamlit.json --cursor-speed 0.5
```

Set `"cursor_speed": 0.5` at the top level of a JSON plan. The CLI flag overrides that default. Each step can override both with its own cursor_speed. The log includes the selected speed per step. The cursor accelerates gradually and slows near its target. At 0.5 an 800-pixel move takes about 1.04 seconds, excluding browser and capture overhead. Typing delay, scrolling, and reading holds are independent.

## 4K output

Run `showflow record examples/plans/streamlit.json --resolution 4k` or `showflow demo --resolution 4k`. Plans also accept `"resolution": "4k"`. The CLI overrides the plan. The default remains 1080p.

4K uses a 3840 × 2160 canvas at 60 fps. The browser viewport fills all space available beneath the toolbar, including the area behind any enabled captions. The recorder checks the JPEG dimensions before encoding. It multiplies the selected CSS page zoom by two and doubles the cursor size independently. Sites using viewport units or responsive breakpoints may lay out differently. The output frame rate includes repeated frames when capture is slower or the view is held.

## Smooth cursor recording

By default the recorder samples the mouse path at 60 positions per second of playback. Each position gets its own browser screenshot and a fixed duration, even when rendering a 4K page takes longer than one frame. This increases recording time. Near the ends of a glide, rounding can put neighboring samples on the same pixel. Page animations and typing still run on the browser clock.

Use `--fps 30` or set `"fps": 30` in a plan for a faster render with fewer samples. The CLI flag takes precedence. Step logs include cursor_frames, the number of planned motion frames, excluding reading pauses.

## Mac-style interaction demo

Run `showflow demo --lab --output interactions.mp4` to record the bundled interactive page. The demo clicks a field, types a collection name, selects text, drags a photo, opens a page menu, previews tools and shakes the pointer. See lab.json for the individual steps. The site and all drag data stay on localhost.

### Motion controls

Use a motion object at the plan level or on individual steps. Step options override the matching plan values. The following example disables the small approach correction and overshoot.

```json
{
  "motion": {
    "seed": 17,
    "curve": 0.045,
    "overshoot": 0,
    "approach": 0,
    "vary_clicks": true,
    "hide_typing": true,
    "park": "auto",
    "scroll_speed": 1
  }
}
```

- The seed and step number control the arc direction, click placement and hesitation. The same plan reproduces the same choices. Changing the live page can change the resulting path.
- The curve is the sideways bend as a fraction of travel distance. Zero gives a straight glide. Overshoot is an optional correction in logical pixels, capped at 2.5 percent of travel. Try 3 for a subtle effect. By default every third step uses a small seeded correction.
- The approach setting ranges from 0 to 0.4. Higher values put the peak speed earlier in the movement and leave more time for a small aiming correction. By default this varies between 0.12 and 0.34. VS Code line targets use the visible text bounds. Typing speed varies within a word and slows at spaces and punctuation.
- Ordinary clicks vary within the central part of the element. Set vary_clicks to false for center targeting. Set hesitation to a fixed number of seconds to override the seeded 0.16 to 0.30 second pause.
- The pointer hides during type and fill and returns on movement. The text caret is independent.
- Scroll actions accelerate and coast to a stop on the video clock. The selected scroll surface receives one scroll position per output frame. Increase scroll_speed for a shorter glide. These are simulated movements, not physical trackpad events.
- After a reading step, scroll, eligible static click or VS Code line demonstration, auto parking checks whether the pointer overlaps the target or its immediate margin and looks for nearby whitespace. Code hovers pause and then move the pointer into the blank space after the line. Parking skips active tooltips, editable fields and open controls. Use `"park_after": false` to disable it on a step. Add "park_after": true to a step to request parking beside its target. Use a target that remains visible after the action.
- A 4K render can take several times the playback duration. Scroll and pointer movement are sampled at the output frame rate. Web animations and text entry still run in browser time.

### Additional step actions

All steps use target. Captions are optional by default. A position pair such as [0.25,0.5] specifies horizontal and vertical fractions within the target. Use values inside 0 to 1. Use simple, unobstructed elements. Both endpoints of a drag must be visible together.

| Action | Behavior |
| --- | --- |
| hover | Move over a tool or show a tooltip. |
| double_click, triple_click | Dispatch browser mouse clicks for word and paragraph selection. Optional selected_text checks the resulting page selection with surrounding whitespace trimmed. |
| select | Hold the mouse down from position to end_position. Use to for a different destination locator. |
| drag | Drag to a destination specified by to with a translucent label and grab feedback. The page handles the drop. Set expect to verify the result. |
| right_click | Send a secondary click. Only page-rendered menus can appear in the screencast. |
| shake | Move back and forth for one second while enlarging and shrinking the pointer. Choose a target with room on both sides. |

CSS cursor values drive the grab, grabbing, crosshair, zoom, resize, copy and prohibited shapes. The recorder emulates these inside Chromium. Browser chrome, operating system menus and native drag images are outside page capture. The shake action is explicitly scripted. Run `python -m unittest` to test motion, controls and video rendering.

## Faster chapter rendering

For a regular JSON plan containing only click, hover and scroll, the command automatically uses the parallel renderer. Reproduce the Streamlit benchmark with

```sh
showflow record examples/plans/streamlit.json --resolution 4k --fps 60 --render-profile balanced --cache-dir ./chapter-cache
```

Choose an empty cache directory for a cold benchmark. The recorder will still visit the live website on subsequent runs. It reuses only identical encoded chapters, keyed on the captured images, playback timing, cursor trajectory, caption, font, encoder settings and renderer version. Cache folders contain unencrypted MP4 clips, so keep them private. Without --cache-dir there is no persistent chapter cache.

- The browser renders a transparent sheet of the selected SVG cursors once per recording. During glides, the page pointer is invisible to the background capture. Each frame gets its own (x, y, shape) on the video clock. New backgrounds are requested on target or cursor changes and every 12 samples. Static backgrounds are reused. This is intended for docs and ordinary controls. Use --pipeline classic for video, fast hover animations or pages that redraw on every mouse move.
- Scrolling samples every planned screen position and reuses a frame when scrolling rounds to the same offset. Identical JPEGs share a buffer within a chapter. FFmpeg receives changes via stdin and applies captions and cursor overlays while Chromium works on later steps. A final stream copy joins the chapters.
- --render-profile accepts balanced (superfast), fast (ultrafast), quality (veryfast), or preview (1080p at 30 fps, ultrafast). The CPU presets use libx264 at CRF 16. Faster presets can produce larger files. --encoder auto probes available H.264 encoders with a real frame, falling back to CPU. Force cpu, h264_nvenc, h264_qsv, h264_amf or h264_videotoolbox as needed. Hardware quality controls are vendor-specific. No space is reserved for disabled captions.
- Plans can specify render_profile, cache_dir, encoder, pipeline and captions. CLI settings override plan settings. For interactive input, streaming steps and plans with typing, selection, drag or other gestures the recorder retains the original capture path. Check the pipeline field in the report. Chapter caching and cursor separation are specific to the parallel renderer. The classic renderer defaults to CPU and quality.
- Use total_s for elapsed time. In parallel mode browser_s overlaps encode_s. finish_s is time remaining after capture, including the final join. frames counts captured backgrounds and anchors, not the number of frames played. The sidecar ending in .cursor.json lists [output frame index, x, y, shape] for glide samples only, in browser pixels. Do not use a plan filename that collides with an output sidecar.

Before a main-window scroll the recorder hit-tests the pointer against the visible content area. If the pointer is over sidebar navigation or an independent scrolling surface, it glides into the content and pauses briefly before scrolling. The step log records the destination under entry (null if no move was needed) and the playback timestamp under scroll_start. This rule covers main-window scroll steps. It does not control nested scroll panes.
Native VS Code recordings store editor bounds so zoom leaves Explorer, tabs and the terminal fixed. Older native recordings without bounds use a fixed view.
