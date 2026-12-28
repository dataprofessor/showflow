# Capture real application windows

Use native recording when the viewer needs the actual browser tabs, editor frame, menus, Codex conversation or app switch. Use a throwaway desktop account and fresh profiles. Open only public material. Check the titles, tabs, bookmarks, sidebars, prompt, notifications and status items before starting. A window filter cannot redact information inside a window.

## Select windows on macOS 15 or later

Install Xcode Command Line Tools and grant Screen Recording to the launching app. Place all windows fully on the main display. Keep them open in one Space. Run this in a separate controller terminal.

```python
from showflow import mac_windows, record_desktop

choices = mac_windows()  # IDs and application names only
for row in choices:
    print(row["id"], row["app"])
ids = [int(s) for s in input("Window IDs separated by spaces > ").split()]
with record_desktop("take.mp4", display="main", windows=ids, fps=30,
                    wallpaper="desktop.jpg", include_menu_bar=True):
    input("Perform the demo, then press Return here to stop.")
```

Use a local wallpaper you have permission to use. Omit the wallpaper for a black background. Request titles locally with `mac_windows(titles=True)` only if you need to distinguish windows. Keep the controller out of the selection. Menu capture is off by default because the active app menu and status items may reveal other activity. Check a short take first.

The selection is fixed. Redirects and tabs in the selected Chrome window stay in frame. A separate popup has a new ID and is excluded. Pre-open approved secondary windows and select them before capture. Never expand the capture to the entire screen as a fallback. Passing no `windows` argument explicitly uses the older, **entire display** mode. Empty or unavailable selections fail.

ScreenCaptureKit supplies the native pointer, frame and application controls. The native movie is silent. This path does not automatically drive the Mac or synthesize a Dock. Use Mission Control on a clean desktop to choose the next window. The OS can omit system overlays from filtered streams. Review each switch. For scripted Mission Control-style transitions between captured surfaces, use named Recorder windows and `switch_window`. That mode uses a presentation layer and may style browser chrome. For page-only output choose `Browser(name="none")`.

## One pointer

For native recording disable any agent's separate cursor overlay at its source. Do not add a second pointer in the video editor. Use `draw_mouse=False` only when a separate synchronized pointer will own the full recording. A pointer baked into an image cannot be reliably removed.

Managed `Recorder` sessions automatically hide recognizable noninteractive agent pointer elements. For an unlabelled overlay, detection requires a blue shadow and repeated movement matching the browser pointer. This can leave the first movements visible. The normal Showflow cursor follows actual mouse events. Use `Cursor(style="mac")` to force the Mac style or `Cursor(auto_replace=False)` to opt out. For a known element, `Cursor(hide_embedded=("#agent-cursor",))` hides it from the start. This cannot reach a separate OS overlay or a pointer added downstream by another recorder.

### Repair a recorded agent pointer

If a separate recorder added the glow to a finished clip, keep the corresponding cursor-free master. Both local inputs must have the same frames, timing, geometry and content. Use a constant-frame-rate SDR MP4 starting at zero. Showflow checks for a moving blue core and halo, restores the affected area from the clean frame and draws its Mac arrow. It copies the original audio. Unsupported shapes, conflicting changes or uncertain alignment can stop export. Inspect the result before use.

```python
from showflow import replace_agent_cursor

stats = replace_agent_cursor("take.mp4", "repaired.mp4",
                             clean="take.clean.mp4", scale=1)
```

The default clean path is the sibling `take.clean.mp4`. Choose scale 2 for a double-density arrow. This repair uses Chromium for Showflow's arrow asset, and FFmpeg to decode and encode. It cannot recover hidden content from a single flattened movie. If the recording also contains a stationary arrow, use the original cursor-free capture and real event track or record the affected segment again.

## Show an executed script

On a Linux recording host with desktop VS Code, Bash, util-linux, Xvfb and FFmpeg, review the inputs before running them. The named editor copies the selected sibling files into its scratch workspace. Without explicit assets, the legacy convenience behavior also copies adjacent CSV files.

```python
from showflow import Recorder

with Recorder("practice", workspace_name="Scene-01-practice",
              resolution="1080p", fps=30) as rec:
    rec.open_editor("Scene-01-practice/swap.py", window="code",
                    assets=["natural.mp4", "precision.mp4", "typing.mp4"])
    rec.open_terminal()
    for name in ("natural", "precision"):
        output = f"cut-{name}.mp4"
        rec.run(f"python3 swap.py {name}", expect_output=f"Open {output}",
                expect_files=[output])
        rec.save_output(output, output)
rec.export("practice.mp4")
```

The script must finish successfully. Showflow checks the transcript, source above the terminal, file creation and the Explorer entry. Save verified results before leaving the context. Existing outputs are never overwritten by `save_output`. This is a disposable directory, not a security sandbox. Use a real standalone terminal for CLI-only demonstrations. For native Mac integrated terminal work, record the real VS Code window and operate its panel directly.

## Play a generated MP4 in Chrome

Use a disposable headed Playwright Chromium context that supports the file codec. Review the local path shown in the address bar. In a continuous desktop capture, prepare the tab while the viewer sees the current page, then activate it once a decoded frame is ready.

```python
from showflow import prepare_playback

clip = prepare_playback(page, "cut-natural.mp4")
clip.bring_to_front()
clip.locator("video").evaluate("video => video.play()")
clip.wait_for_function("document.querySelector('video').ended")
page.bring_to_front()
```

Browser autoplay settings may require a user click. Keep the same selected window and verify that the tab opens inside it.

## Hand off editable captions

Export a clean master directly from the project with `captions=False`. Use final export times in seconds. This example assumes a master longer than two seconds.

```python
from showflow import export_hyperframes

export_hyperframes("practice.mp4", "studio",
    captions=[dict(start=0, end=2, caption="Inspect the source clips.")],
    assets=["cut-natural.mp4", "cut-precision.mp4"])
```

Open the composition in HyperFrames. Edit the timed caption elements in index.html or edit captions.json and pass it back to the exporter with a new output directory. The package also includes SRT, WebVTT and copies of explicitly selected media. The master and its audio are copied without transcoding. This interchange does not split a flattened desktop into editable window layers. Review the master and metadata before sharing.
