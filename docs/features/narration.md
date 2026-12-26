# Narration

Start with [local narration](../GETTING_STARTED.md#add-local-narration). Run `showflow download` before previewing Kokoro voices. Examples below assume you supply the named projects and JSON scripts. Hosted providers receive your text and may bill you.

## Give viewers time to follow along

Pick a visible result and write one short explanation for it. In instructor mode, Showflow gives the pointer time to settle and starts speaking after the action. Export measures the actual voice clip and extends the scene when needed. You can change the voice or script without repeating the interaction.

```python
from showflow import Browser, Narration, Recorder

with Recorder("functions", resolution="1080p", fps=60,
              browser=Browser(theme="dark"), captions=True,
              humanization="instructor", camera="instructor",
              pacing="adaptive", pause_mode="auto", workers="auto",
              narration=Narration(voice="af_heart"),
              breathing_room=0.55, quality_check=True) as rec:
    rec.open("https://docs.python.org/3/library/functions.html#enumerate",
             ready_selector="#enumerate", caption="Python's built-in functions")
    rec.explain([
        ("enumerate", "Use enumerate to get a counter and a value together as you loop."),
        ("start=0", "Counting begins at zero by default.", "zero"),
    ], target="#enumerate")

stats = rec.export("functions.mp4")
print(stats["scene_timing"])
```

- `rec.explain` drags across each phrase and verifies the browser selection. Use selectable, visible text with a stable parent. A failed selection stops the recording. Use `rec.highlight` for custom captions.
- `hold="auto"` estimates reading time. Set `hold=4` for a four-second minimum after an action. Add `rec.pause(1.5)` to extend the current browser scene without a new chapter. Voice timing can extend a short hold.
- Choose `sync="scene"` for an introduction, `"action"` to speak during an interaction or `"settled"` to explain its result. Per-action settings override export defaults. Set `breathing_room` in seconds after speech. Caption fades can require more time.
- `pause_mode="auto"` checks for visible animations, video, canvas and loading indicators. Choose `"live"` for a changing feed or timer and `"static"` to hold a captured frame. Motion detection can miss JavaScript updates. Live pauses take real time. If speech outlasts the capture, Showflow holds the final frame and flags significant extensions in QA. Re-record with a longer live hold for continuous motion.
- Choose `humanization="natural"` (Recorder default), `"precise"`, `"instructor"` or `"energetic"`. Agent lessons default to instructor pacing. Narration remains opt-in.

### Match a highlight to a spoken term

Pass `narration=True` or a `Narration` instance to the browser `Recorder` to prepare inline speech before each action. With `record` or a browser `Agent`, set both `narration=True` and `narration_first=True`. This is optional. For an external script or to choose the voice after recording, pass narration only at export.

The two-item form of `explain` finds the first literal mention of the selected text. The three-item form above selects `start=0` as the narrator says “zero”. For a single selection use `rec.highlight("start=0", target="#enumerate", narration="Counting begins at zero.", cue="zero")`. Unmatched automatic cues fall back to settled speech. An explicit cue must occur in the script.

Showflow synthesizes the lead-in and the phrase starting at the cue separately. It measures the lead-in audio and aligns the start of the second clip to the end of the drag. A short audible break is possible. This aligns one cue per selection. It does not transcribe every word. Hosted synthesis may send two billable requests per line during capture, even if you cancel before export.

Export from the same recorder to reuse prepared audio in memory. The saved project retains the text. Opening it in a new process, editing the script or changing voices requires synthesis again and may change timing. Inspect `voice_start_s + cue_s` against `selection_s` for each cued scene at normal speed. Use `pause_mode="live"` for changing results. Showflow measures the audio to budget capture time, but the application continues running during processing.

### Follow each spoken word

For local English Kokoro narration, install the optional timing tools and the standard voice model.

```sh
python -m pip install "showflow[words]"
showflow download
```

Introduce the task before naming the function. In this example the viewer wants a numbered list, but a plain loop only supplies the names.

```python
from showflow import Recorder

with Recorder("numbered-list", narration=True, word_timing=True,
              humanization="instructor", captions=False) as rec:
    rec.open("https://docs.python.org/3/library/functions.html#enumerate",
             narration="Imagine numbering the seasons. A loop gives you each name. Where do the numbers come from?")
    rec.highlight("enumerate", target="#enumerate",
                  narration="Python provides enumerate to pair each name with a counter.")

result = rec.export("numbered-list.mp4", word_captions=True)
print(result["words"])  # text, scene, start and end in seconds on the exported timeline
```

`word_timing=True` reads the model's phoneme durations from a temporary copy of the verified graph. It generates a single utterance for each line, so a named cue can occur within a sentence without a splice. A scene can still select one phrase. Use a separate highlight for each additional selection. Timings come from synthesis and may differ slightly from perceived speech boundaries.

Use short lines (up to 500 phoneme symbols), spell out numbers and attach punctuation to words. An explicit cue should match a spoken word. The original model files remain unchanged. This mode keeps audio in memory, bypasses the persistent WAV cache and needs the same recorder for export. It supports inline Kokoro speech only. Export with `word_captions=True` to burn in the active word using FFmpeg with libass. Turn regular captions off to prevent overlap. Omit `word_captions` for timing data alone. Treat the returned word list as a transcript when sharing results.

### Faster revisions

Use `workers="auto"` for one or two render workers or `encoder="benchmark"` to time working H.264 encoders on this machine. `capture_speed="fast"` skips spare typing delays when each keystroke is captured individually. Fast mode also reuses recent screenshots during movement over unchanged elements. Drags, changing hover targets and detected animations get fresh screenshots. Keep natural speed for pages that respond to typing delays or paint outside the DOM. Adaptive exports report corrections in each scene, including shorter static tails, longer result holds and suppressed short zooms.

`Narration(persistent=True)` lets Kokoro reuse audio across exports. This saves private speech files on disk until you run `Narration.clear_cache()`. Review `cache_hits`, `transition_cache_hits`, `narration` and `scene_timing` in the export result. When calling standalone `export` on a saved project, pass your preferred export settings again.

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

## Optional narration

Record with a saved project, then add narration at export. Each key in the script is the original scene number in timeline.json. Omit any scene to leave it unvoiced. You can mix your own PCM WAV recordings with synthetic speech.

```json
{
  "1": {"file":"voice/intro.wav"},
  "2": {"text":"Replace the green color code with blue, then save.", "offset":0.6}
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
from showflow import Narration, export

voice = Narration(provider="assemblyai", voice="aai-montgomery",
                  model="assemblyai-tts-1-1", script=Path("voice.json"), speed=1.02)
export("Studio.project", "narrated.mp4", narration=voice)
```

For Kokoro, `--voice` and `voice=` also accept stock names. The original `--kokoro-voice` and `kokoro_voice=` options remain available. A local Piper model still selects Piper automatically.
