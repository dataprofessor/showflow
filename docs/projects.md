# What is a .project folder?

The [browser Quickstart](GETTING_STARTED.md#quickstart) saves two outputs. Share **tutorial.mp4** with viewers. Keep **tutorial.project/** to make another version without opening the site again.

`Recorder("tutorial")` chooses the project name. `rec.export("tutorial.mp4")` chooses the video filename independently.

| Keep together | What it contains |
| --- | --- |
| `project.json` and capture assets | Scene information and the recorded frames |
| `timeline.json` | The order and timing of the scenes |
| `narration.json` | Speech text supplied during capture |

Copy the **entire folder** if you move the project. Keep it private if the recording contains sensitive text or screenshots.

## Edit a scene

Open `editor.html` inside the project folder in a browser. Select `timeline.json`, adjust a caption or scene duration and download the edited timeline. Keep the original file for comparison. To render with your changes, run this beside the project and the downloaded `edited.json` file.

```sh
showflow export tutorial.project edited.mp4 --timeline edited.json --captions
```

## Make a review copy

Run this beside `tutorial.project/`. It reads the original frames and leaves your first MP4 intact.

```python
from showflow import Project

project = Project.load("tutorial")
project.export("review.mp4", quality="draft")
```

## Add a voiceover

Run `showflow download` once for local Kokoro voices. Then use the narration lines saved by the Quickstart.

```python
from showflow import Project

Project.load("tutorial").export("spoken.mp4", narration=True)
```

Use a fresh project name for a new take. A different click or a changed web page needs a new recording. Direct helpers such as `record_page` and `record_desktop` produce a video without this editable timeline.

[Choose a voice](features/narration.md) · [Export settings](features/export.md) · [Project API](api/project.md#project)

## Replace one recorded scene

**Since 0.1.12.** Use [`project.rerecord_scene()`](features/verification.md#record-a-replacement-scene) to capture a fresh scene and insert it into a new project in one call. To reuse a scene from another saved project, follow the steps below.

**Since 0.1.11.** Run `python examples/verified.py` from the repository root to create `verified.project`. Then record the new destination and replace scene 2. Showflow copies the other scenes without repeating their browser actions.

```python
import showflow as sf

with sf.Recorder("redo", resolution="1080p", fps=30, browser=sf.Browser(name="none")) as rec:
    rec.open("https://docs.python.org/3/tutorial/index.html", caption="The Python Tutorial")
    rec.expect_text("The Python Tutorial")

updated = sf.Project.load("verified").replace_scene(2, rec.project, output="updated")
updated.export("updated.mp4", quality="fast", provenance=True)
```

Both original projects stay intact. Use one-based capture numbers, even if you reordered the timeline. The replacement defaults to the first scene of the new recording. Pass `source_scene=2` to choose its second scene. Each selected scene must occur once in its timeline.

Use strict, editable browser projects with matching capture settings, including resolution, frame rate, browser frame and cursor. In 0.1.17, retakes keep the original narration by default, including project-local WAV files. If the scene had no line, the new take can supply one. Set `preserve_narration=False` to adopt the replacement audio or silence. Review transitions and later steps to confirm they still make sense.
