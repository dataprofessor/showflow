# Narrate your first recording

Turn the silent Python tutorial into `spoken.mp4` without repeating any clicks.

**Requirements** · macOS, Windows or Linux. Complete the [Quickstart](../GETTING_STARTED.md#quickstart) and keep `tutorial.project`. Allow about 115 MiB for the first model download.

<video controls playsinline preload="metadata" aria-label="Python documentation walkthrough with the local Kokoro voice" src="../media/spoken.mp4"></video>

## Agent prompt

```text
Use the saved tutorial.project in this directory. Check its narration script
and run showflow download if the local model is missing. Use local Kokoro
with af_heart and adaptive pacing to export spoken.mp4. Keep tutorial.mp4.
Check the output for audio and video and verify the speech follows the click.
```

## Python instructions

Narration is off by default. The standard installation includes Kokoro ONNX. Download the model and voices once (about 115 MiB), then list the available voices.

```sh
showflow download
showflow voices
```

Run this Python snippet in the same directory to narrate the saved capture without visiting the site again. The default voice is `af_heart`. To choose another, import `Narration` from `showflow` and replace `True` with `Narration(voice="am_michael")`.

```python
from showflow import Project

Project.load("tutorial").export("spoken.mp4", narration=True, pacing="adaptive")
```

For narrated demos, pass `pacing="adaptive"` to shorten automatic pauses where the picture is still. The default `"original"` preserves reading time. Both allow extra time for the voice to finish.

## Check the result

Play `spoken.mp4` with sound on. You should hear the instruction to open the tutorial and then the cue to choose a chapter. The original `tutorial.mp4` stays silent.

[Compare voices](../visual/audio.md) · [Time a lesson to the narration](../features/narration.md#give-viewers-time-to-follow-along)
