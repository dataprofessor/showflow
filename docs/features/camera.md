# Camera and zoom

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

## Data Professor preset and smart camera

```sh
showflow record examples/plans/streamlit.json renders/Tour --preset dataprofessor --project
showflow export renders/Tour/Tour.project renders/Tour/draft.mp4 --draft
showflow export renders/Tour/Tour.project renders/Tour/final.mp4 --workers 2
```

You can also put `"preset": "dataprofessor"` in the JSON plan. This preset selects 4K at 60 fps, dark Chrome with macOS styling, cursor speed 0.5, 6% browser padding, smart camera and Inter captions with 50% panel transparency, 12% text transparency, 2.5 px blur, 0.18 s fades and a #3A8EEE step badge. Each step needs a caption unless you pass `--no-captions`. Explicit plan settings take priority over preset defaults. CLI flags override the corresponding plan settings. Individual numeric step camera levels still take priority during capture.

Use `--camera smart` on `showflow record` or `showflow export`. New captures store normalized element bounds, interaction times, cursor state and panel checks in the timeline. The camera frames buttons, code blocks or the enclosing form, holds nearby targets at the same focus and waits for scrolling to finish before reframing. It uses a gentle 1.14× close-up when the target fits, otherwise retaining a full view. For a recorded reach, the camera uses the arrival time to plan its ramp and starts up to 280 ms before the first movement. A dead zone keeps the prior focus when a nearby target and its tooltip fit with room to spare. Wide editor and terminal targets keep their surroundings visible. The camera returns to full width at app switches and at the end.

On layered recordings the renderer projects the pointer hotspot through the camera transform on every frame, then composites the original cursor sprite. Its size stays constant during camera moves, even on a stationary hover. Use `--cursor-size` to change the size independently. Earlier layered projects fall back to the cursor track. Classic plans with forms use an offline pass on the captured frames for smart framing. Only `--project` keeps the editable capture.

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
