# Narration

Start with [local narration](../GETTING_STARTED.md#add-local-narration). Run `showflow download` before previewing Kokoro voices. Examples below assume you supply the named projects and JSON scripts. Hosted providers receive your text and may bill you.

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
