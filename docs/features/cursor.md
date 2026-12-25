# Cursor and keyboard sounds

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

## Keyboard sound

Showflow includes 35 recorded key presses and releases. Local samples override the bundled sounds for each matching key family. If neither source is available, Showflow synthesizes that family. The mixer varies samples and volume within six families and adjusts release timing to the typing pace. Browser `type` and `press`, VS Code edits and saves, and terminal commands generate sound. Instant browser `fill` is silent. Long editor insertions sound like a single paste shortcut.

Use `--keyboard-volume 0.65` (default) on `showflow record`, `showflow agent`, `showflow tutorial` record or `showflow export`. The range is 0 to 1. Set it to 0 to mute. Plans and the recording profile accept `keyboard_volume`. Projects retain per-scene timing and sound families, so you can adjust the mix offline. Older timelines without `keystrokes` remain silent.

```sh
showflow export Studio.project quieter.mp4 --keyboard-volume 0.35
```

## Mac-style cursors



The default overlay in cursor.js draws an outlined arrow, pointing hand and I-beam. It inspects the DOM under the mouse during motion and scrolling, and uses the page's native input caret during reading pauses. Clicks rely on the site's own focus and selection feedback. No click halo is added. To show individual keystrokes after clicking a field, use a step like

```json
{"action":"type","target":"input","value":"Coast","result":"Coast","delay_ms":150,"caption":"Search for a photo."}
```

This types at the current insertion point. The optional result checks the whole resulting input value. Use fill to replace the value at once. The pointers are custom approximations rendered in the page. They cover ordinary DOM elements, not browser chrome, native menus, custom canvas hit regions or cross-origin iframe contents. Site-specific caret styling and browser support for caret-animation can affect blinking.

## Cursor speed

The Natural default is 0.5. Lower values slow pointer travel. Try 0.35 for a deliberate walkthrough or 1 for brisk movement. Values from 0.05 to 5 are accepted. The multiplier applies to the new distance-based timing curve. A value of 1 does not exactly reproduce the old fixed-step recorder.

```sh
showflow record examples/plans/streamlit.json slow.mp4 --cursor-speed 0.35
showflow record examples/plans/streamlit.json --cursor-speed 0.5
```

Set `"cursor_speed": 0.5` at the top level of a JSON plan. The CLI flag overrides that default. Each step can override both with its own cursor_speed. The log includes the selected speed per step. The cursor accelerates gradually and slows near its target. At 0.5 an 800-pixel move takes about 1.04 seconds, excluding browser and capture overhead. Typing delay, scrolling, and reading holds are independent.

## Smooth cursor recording

By default the recorder samples the mouse path at 60 positions per second of playback. Each position gets its own browser screenshot and a fixed duration, even when rendering a 4K page takes longer than one frame. This increases recording time. Near the ends of a glide, rounding can put neighboring samples on the same pixel. Page animations and typing still run on the browser clock.

Use `--fps 30` or set `"fps": 30` in a plan for a faster render with fewer samples. The CLI flag takes precedence. Step logs include cursor_frames, the number of planned motion frames, excluding reading pauses.

## Mac-style interaction demo

Use `showflow record examples/plans/streamlit.json --os mac` to try the pointer on the Streamlit docs. Adjust the plan with the controls below.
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


## Local keyboard and Dock assets

Showflow reads media from `~/.config/showflow/assets/` at capture and export time. Set `SHOWFLOW_ASSET_DIR` to use another folder. Custom files stay on that machine. To reproduce an export elsewhere, transfer the same assets separately.

- **Keyboard.** Put WAV files in `keys/` under the asset folder. Use a family name (`letter`, `symbol`, `space`, `enter`, `modifier`, or `navigation`) followed by two digits, for example `letter00.wav`. Each file holds up to one second of stereo 16-bit PCM at 24 kHz. The left channel contains the press and the right contains the release.
- **Mission Control.** For the optional `custom` Dock only, place a 1774 × 887 PNG named `dock.png` in the asset folder. The renderer crops two rows of four icons centered near x = 259, 672, 1093 and 1513, at y = 251 and 641. Custom mode requires this sheet. The [bundled Dock styles](desktop.md#dock-styles) work without local files.

Use media you have permission to include in your recordings.
