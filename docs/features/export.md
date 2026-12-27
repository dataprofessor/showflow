# Export and performance

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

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

## Check a draft before the final render

In 0.1.17, try `project.export("draft.mp4", quality="draft", auto_correct=True)` for a 720p, 30 fps [review pass](review.md#review-and-repair-a-recording). Each pass reuses compatible scene encodes from the project cache. Changing resolution for the final export requires fresh encodes. The automatic encoder probe is reused within the process for the same FFmpeg path, profile, scale and frame rate.

Look in the export JSON for `encoded_scenes`, `cache_hits`, `render_seconds`, `qa_seconds` (when enabled) and `narration.seconds` for speech preparation. Pass statistics describe the selected render. Total `seconds` includes retries. Speech is prepared once per export. To retain compatible speech between separate exports, use `Narration(persistent=True)` or add `--persistent-voice-cache` with `--narration tutorial.project/narration.json`. Only opt in on trusted machines. Run `showflow clear-cache` to remove saved voice clips.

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

## Render folders

With no output argument, the recorder creates `renders/streamlit/streamlit.mp4` relative to the working directory, using the plan filename as the project name. The timing report, cursor trace and optional review files stay beside the video. Repeat runs create sibling folders such as `streamlit-02`. Supply a directory as the second argument to name a project yourself. An explicit MP4 path keeps the original behavior and can overwrite files with the same stem.

## 4K output

Run `showflow record examples/plans/streamlit.json --resolution 4k`. Plans also accept `"resolution": "4k"`. The CLI overrides the plan. The CLI defaults to 1080p. The Python Recorder defaults to 4K.

4K uses a 3840 × 2160 canvas at 60 fps. The browser viewport fills all space available beneath the toolbar, including the area behind any enabled captions. The recorder checks the JPEG dimensions before encoding. It multiplies the selected CSS page zoom by two and doubles the cursor size independently. Sites using viewport units or responsive breakpoints may lay out differently. The output frame rate includes repeated frames when capture is slower or the view is held.

## Streaming and recovery

Use --stdin to replace the steps array with newline-delimited JSON actions. Close stdin to render. With --interactive the recorder also prints JSON observe events containing the current path, title and up to 120 DOM controls. Wait for each observe event before sending the next step. Other stdout lines are timing records. If a target is missing or from_path mismatches, an observe event includes a reason and local recovery screenshot path. Supply a replacement action. At EOF the recorder saves successful steps in OUTPUT.accepted.json for deterministic replay.

This is a local interface for a planner. No AI service, API key or automatic interpretation of prose is included. Only run trusted plans. Clicks and key presses have real effects. Use test data. Screenshots, accepted plans, controls, captions and videos may expose typed values or private page content.

## Measurements

Screencast JPEGs and explicit boundary screenshots go to a background worker. All frames are available to the editor. A separate review filter compares 96 by 60 grayscale thumbnails against the last selection, keeping mean absolute changes of at least 1.5 or a new incoming frame after two seconds. Use --review to retain selected JPEGs in a new OUTPUT.review directory. Small changes can be missed by this filter, so DOM checks drive verification. Temporary disk use grows with captured frames. Intended for short single-tab walkthroughs.

The JSON reports startup, target lookup, action (including dispatch and any navigation wait), verification, chapter boundaries, total browser time including cleanup and optional review export, and encoding time. Frame counts include boundary screenshots. Review counts measure local filtering, not token savings. A video can contain repeated frames during holds.

Inspired by [Freefall](https://github.com/walidboulanouar/freefall) and its [change gate](https://github.com/walidboulanouar/freefall/blob/main/src/freefall/capture/gate.py). The implementation uses Playwright Python Screencast and FFmpeg.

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
