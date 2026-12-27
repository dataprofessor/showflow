# Frames and backgrounds

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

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

- `--browser-padding` centers the entire browser with rounded corners and a soft shadow. Use 0–30% of the canvas height or 0–324 pixels at 1080p (doubled at 4K). At 6%, the window fills about 88% of each dimension. In 0.1.17, padded side-by-side projects with recorded window bounds get separate soft shadows and antialiased corners that follow each window during a drag. The default is full screen.
- `--background` accepts [Spectrum names](../visual/spectrum.md) with `--background-theme light` or `dark`, `tide`, `aurora` (browser default), `mist`, `midnight` or a solid hex color such as `'#253044'`. A background needs a nonzero margin to be visible.
- `--caption-position above` or `below` reserves space outside the browser. These modes default to 64 pixels of vertical padding at 1080p (about 6%) with a 60-pixel minimum. The caption background tightens to fit while the text stays the same size. With either mode, use `--caption-align left`, `center` or `right` to align to the window. Long captions stay inside the canvas. Contrast follows the background. Enable captions with `--captions`.
- The default `--caption-position overlay` keeps captions on the page. With `--caption-align bottom-center`, the caption sits inside the lower browser edge, leaving the entire background margin clear. Use `--browser-padding 0 --caption-position overlay` to remove a saved background on export.

Equivalent JSON plan settings are `"browser_padding": "6%"`, `"background": "aurora"`, `"caption_position": "overlay", "caption_align": "bottom-center"` and `"captions": true`. The layout is applied during rendering, so the page viewport and cursor coordinates stay unchanged. Saved projects allow new layout choices at export.

### Frosted glass and transitions

With captions enabled, the recorder blurs the moving page inside the rounded caption area before drawing the text and badge. The first caption starts fully visible and the last stays visible through the final frame. At each step change the outgoing caption fades out, then the new one fades in. Short scenes limit each fade to a quarter of the scene.

- `--caption-blur 8` sets the Gaussian blur in 1080p pixels (0 to 32). The radius doubles at 4K. Use 0 for a clear backdrop.
- `--caption-fade 0.18` sets seconds per fade (0 to 2). Use 0 for instant changes.
- The defaults are 8 and 0.18. Both work with `showflow record`, `showflow demo` and `showflow export`. JSON plans use `caption_blur` and `caption_fade`. Saved projects retain these settings. Earlier projects use the new defaults unless overridden.

For the Streamlit preview, use `--captions --caption-transparency 42% --caption-font inter --badge-color dataprofessor-blue --browser-padding 6%`. For the previous rendering style, add `--caption-blur 0 --caption-fade 0`.

Position the whole caption with `--caption-align` or the JSON setting `"caption_align": "top-left"`. Recording, demo and offline export support the same options.

| Placement | Left | Center | Right |
| --- | --- | --- | --- |
| Below the browser toolbar | `top-left` | `top-center` | `top-right` |
| Bottom of the page | `bottom-left` | `bottom-center` | `bottom-right` |

The default is `bottom-left`. The aliases `left`, `center` and `right` still select bottom positions. Insets are 28 pixels at 1080p and 56 pixels at 4K.

Wrap commands, filenames and code references in single backticks inside a caption to show them in DejaVu Sans Mono Bold. Code uses the same neutral white or charcoal color as the surrounding text. The backticks are formatting marks and do not appear in the video. Use the same syntax in JSON, plain-text Caption instructions or the timeline editor. This styling does not execute code.

```json
{"captions": true, "caption_align": "top-center", "steps": [
  {"action": "scroll", "target": "pre", "caption": "Run `pip install streamlit`, then `streamlit hello` to test it."}
]}
```

Set `"browser_frame": "chrome"`, `"safari"` or `"none"` and `"captions": true` or `false` at the top level of the plan. CLI options override these values. The demo supports the same browser and caption switches. Captions use a compact translucent background. The recorder samples the selected upper or lower part of the page at the beginning, midpoint and end of each scene. Dark pages get a light background with dark lettering. Light pages get a dark background with white lettering. Both use 30% background transparency (70% opacity) by default. The palette stays fixed within a scene and also adapts when exporting saved projects. In overlay mode the page extends behind the text, so important controls near the caption may be covered. With captions off, the full page remains visible. The no-frame, no-caption mode fills the entire canvas with the page.

The frames are drawn by toolbar.html in an isolated Chromium page and composited by FFmpeg. The recorder still controls Chromium. The toolbar controls are visual only. The Chrome style uses a 40-pixel tab row and 48-pixel navigation row based on a desktop Chromium session and the supplied Mac recording. It updates the active title, same-origin favicon when available, and address at navigation cuts. The single-tab Safari style uses a 52-pixel row, a centered site address and grouped controls modeled after [Apple’s Mac screenshot](https://www.apple.com/safari/). Both sizes double at 4K. These are approximations and cannot replicate native browser menus, extensions, account state or real user profiles.

### Browser OS appearance

Chrome tabs, address text and buttons default to 150% on new recordings. Use `--chrome-ui-scale 1.25` for 125% or `--chrome-ui-scale 1` for the original size in `showflow record`, `showflow demo`, `showflow agent` or `showflow tutorial` record. Plans use `"chrome_ui_scale": 1.5`. This reserves more height for Chrome while keeping page zoom, Safari and desktop scenes unchanged. Saved projects retain their captured toolbar.

Use `--os mac` (default) or `--os ubuntu` in `showflow record` or `showflow demo`. Set `"os": "ubuntu"` at the top level of a plan. The command line takes precedence. This changes the visual frame only. The host OS, Chromium engine, site fonts, keyboard behavior and cursor stay unchanged. With `--browser-frame none` the OS setting has no visible effect. Safari requires Mac.

```sh
showflow record examples/plans/streamlit-zoom.json --os ubuntu
showflow record examples/plans/streamlit.json --os ubuntu --theme dark --resolution 4k
showflow record examples/plans/streamlit.json --os mac --browser-frame safari
```

The Ubuntu Chrome frame approximates Ubuntu's Yaru desktop theme with right-aligned window controls and a neutral tab strip. It uses the unmodified Ubuntu Sans variable font from Canonical’s [fonts-ubuntu package](https://archive.ubuntu.com/ubuntu/pool/main/f/fonts-ubuntu/fonts-ubuntu_0.869+git20240321-0ubuntu1_all.deb), distributed under the [Ubuntu Font Licence](https://github.com/dataprofessor/showflow/blob/master/src/showflow/fonts/Ubuntu-LICENSE.txt).

On Mac, both toolbar styles prefer the macOS system font (San Francisco). When unavailable, the recorder embeds a local Latin subset of [Inter](https://rsms.me/inter/) from @fontsource-variable/inter 5.3.2 under the [SIL Open Font License](https://github.com/dataprofessor/showflow/blob/master/src/showflow/fonts/Inter-LICENSE.txt). Keep the fonts folder alongside toolbar.py. Other scripts fall back to fonts installed on the recording machine. Website typography remains under the site's control.

The address field omits credentials, query parameters and fragments. Paths, tab titles and page contents may still expose private data. Cursor traces use page coordinates. Add the toolbar height to the y coordinate when comparing them with video pixels.

### Optional presentation effects

```sh
showflow export renders/Tour/Tour.project renders/Tour/styled.mp4 \
  --clicks --spotlight --shortcuts --cursor-size 1.2 --watermark 'Data Professor' \
  --intro 'Streamlit essentials' --outro 'Try it yourself' \
  --browser-padding 6% --background '#143561,#583E93'
```

The same switches work with `showflow record`. Use underscore names in JSON plans. All these effects are off by default. Clicks pulse at the recorded pointer. Spotlight dims the surrounding page. A press step such as `Control+a` shows a fading shortcut label with `--shortcuts`. Titles are two seconds each. Watermark accepts custom text and defaults to Data Professor when the flag is used alone. Cursor size is a multiplier from 0.5 to 1.5. Set it at capture time for classic footage because the cursor is embedded. Automatic click, shortcut and spotlight overlays need new interaction metadata.

For a custom vertical gradient, supply two comma-separated hex colors. For a photograph use `--background-image path/to/photo.jpg`. The picture is center-cropped to cover the canvas. An image automatically enables padding when needed and is copied into saved projects. Avoid sharing private photos or captured pages in a project archive.

Use `--draft` on offline export for a fast 1280×720, 30 fps review copy. This overrides export resolution and profile, reduces 4K inputs before compositing, and skips a full-size master. Use regular export for final quality. `--workers 2` on either command allows two simultaneous scene encodes. The default is one to limit memory use. Additional workers can be slower on constrained machines.

The renderer composites repeated static frames once and restores their exact holds before encoding. It preserves cursor, camera, toolbar and caption changes. Offline exports reuse complete cached scenes, so editing a single caption normally only re-encodes that scene. Changes to the scene count, framing or global style can invalidate more scenes.
