# Desktop and terminal setup

Choose the example that matches your computer. Start with [Showflow and Chromium](GETTING_STARTED.md#installation). On macOS or Windows, a Linux cloud computer can run an X11 job while your laptop is off if that job and computer stay active.

- [Arrange VS Code and a browser with Showflow](#managed-windows)
- [Recreate the exact homepage GIF](#run-the-streamlit-app-from-the-preview)
- [Record a terminal](#terminal-recording)

For examples that use repository files, run these commands once in the activated environment.

```sh
git clone https://github.com/dataprofessor/showflow.git
cd showflow
```

## Managed windows

Showflow 0.1.17 includes a **managed window preview** for macOS and Windows. After installation, run `showflow capabilities` and `showflow doctor`. The first checks prerequisites without opening a window or requesting permission. The second launches Chromium to check that it works. On 0.1.16, use Linux X11 for split views.

```python
from showflow import capabilities

info = capabilities()
print(info["platform"], info["backend"], info["side_by_side"])
print(info["reasons"])
```

`Recorder(backend="auto")` chooses the host. `environment` controls styling. Choose `backend="browser"` to block native windows.

| Host | Backend | Managed capture |
| --- | --- | --- |
| macOS | `screencapturekit` | VS Code and Chromium. Apple Terminal with zsh requires macOS 15+, Xcode Command Line Tools and Screen Recording permission. |
| Windows | `windows` | VS Code and Chromium. Start the app separately before capture. Standalone shell and full desktop capture are unavailable. |
| Linux | `x11` | VS Code, Chromium and a separate GTK/VTE terminal with Bash or zsh. |

On macOS and Windows, install desktop Visual Studio Code and sign into a graphical session. Set `VSCODE_DESKTOP` to the actual executable if detection fails. Showflow launches an isolated VS Code profile, captures the workbench through Electron and arranges it with the Playwright page in the recording. It leaves your personal windows in place. This path needs neither Xvfb nor access to the whole screen. Run `python scripts/check_host_capture.py` from the checkout to test a split view using Python’s local documentation. Add `--terminal` on Mac or Linux to execute the edited script and verify its output.

For an editable Streamlit lesson on a Mac, follow [Apple Terminal setup](#macos), install Streamlit in the active environment and use an existing trusted `app.py` with a visible title. Leave port 8501 free.

```python
from showflow import Recorder

with Recorder(backend="auto", resolution="1080p") as rec:
    rec.open_editor("app.py", window="code")
    rec.open_terminal(window="terminal")
    rec.run("streamlit run app.py", wait_for_url="http://127.0.0.1:8501")
    rec.open("http://127.0.0.1:8501", window="app", ready_selector="h1")
    rec.switch_window("code")
    rec.layout("auto", windows=["code", "app"])

rec.export("lesson.mp4")
```

### Linux display setup

Use Linux x86-64 for the original X11 workflow. On Debian or Ubuntu, run these commands from the checkout.

```sh
sudo apt update
sudo apt install xvfb xauth x11-xkb-utils libxtst6 fonts-dejavu-core
bash scripts/setup-desktop.sh
```

The setup script can download VS Code into the local Showflow tools directory. To use an installed copy, set `VSCODE_DESKTOP` to the desktop executable. Showflow creates a private display and opens a disposable copy of the file. For lessons with a standalone terminal also install the [Linux terminal dependencies](#linux).

[Record a split view](visual/layouts.md#record-a-complete-example) with no manual positioning. The following fixed-coordinate instructions apply only to the homepage GIF.

## Run the Streamlit app from the preview

From the repository root, run these commands in a Python 3.11 or 3.12 virtual environment. Start Streamlit in the example folder so pandas can find `visits.csv`.

```sh
cd examples/live
python -m pip install streamlit==1.51.0 pandas==2.3.3 altair==5.5.0
python -m streamlit run app.py --server.runOnSave=true --theme.base=dark
```

The linked app contains the final blue chart. To repeat the edit, start with `color="#22C55E"`, then change it to `color="#3A8EEE"` and save. Hover over Thursday’s bar to check the value. The [Altair chart](https://docs.streamlit.io/1.51.0/develop/api-reference/charts/st.altair_chart) keeps weekdays in CSV order with `sort=None`. The bar width is relative to the space for each weekday. Reduce `width={"band": 1.03}` to `width={"band": 0.85}` for wider gaps.

### How the README GIF was made

From the repository root, run `python examples/live/make_gif.py` with FFmpeg on your PATH. It reads the bundled [60 fps MP4](media/streamlit.mp4) and writes a looping 20 fps `streamlit.gif` in the current directory. The script refuses to overwrite an existing output. No desktop setup is needed for this step.

## Terminal recording

Use Showflow 0.1.10 or later and complete the [Chromium setup](GETTING_STARTED.md#install-showflow).

### macOS

On macOS 15 or later, install Xcode Command Line Tools (`xcode-select --install`) and allow Screen Recording for the app launching the script. See [the native Terminal example](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/mac.py). From the repository root, run

```sh
cd examples/terminal
python mac.py
```

Showflow opens a separate Apple Terminal window, starts an interactive zsh session and captures that window with ScreenCaptureKit. Keep it visible and avoid switching tabs or typing into it. The window uses your Terminal profile. Choose the font, colors and size there before recording. The Linux background and transparency options do not style Apple Terminal. To frame the exported video on a local wallpaper, follow [the macOS example](https://github.com/dataprofessor/showflow/blob/master/README.md#troubleshoot-issues). The framing step uses FFmpeg and Pillow independently of the recorder.

The README GIF shows Apple Terminal on a disposable macOS 26 runner. The [recording setup](https://github.com/dataprofessor/showflow/blob/014270f4be494c81dddec8d795bb3e395206f22c/.github/workflows/mac-terminal.yml) uses a 104 × 24 dark profile with 15 pt Menlo. The demo activates a Python virtual environment named `showflow`, shortens the runner hostname, and pauses between command arguments. To preserve the red, yellow and green window buttons, the runner records the Terminal area of its disposable display and excludes other windows. The standard recorder captures only the selected window and keeps your username and hostname out of its prompt. In that mode, macOS may display a sharing badge.

Commands run in the script's current working directory with your account permissions and a temporary shell home. Use only trusted commands, keep secrets out of the recording and use a disposable copy of your project if commands change files. If the window cannot be identified, capture stops without falling back to the full screen.

### Linux

On Debian or Ubuntu, install the native dependencies with

```sh
sudo apt install xvfb xauth zsh bash util-linux fonts-dejavu-core python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-vte-2.91 libxtst6
```

```python
from showflow import Recorder

with Recorder(environment="macos", background="tide",
              terminal_background="#1E1E1E", terminal_transparency=0.30) as rec:
    rec.open_terminal()
    rec.run('echo "Hello from Showflow"')
rec.export("terminal.mp4")
```

The recorder runs a real shell in GTK/VTE on a private X11 display. `environment="macos"` styles the window and defaults to zsh. `environment="ubuntu"` defaults to Bash. Both run on Linux. Use `rec.open_terminal(shell="bash")` to override the shell. Replace `background="tide"` with `background_image="wallpaper.jpg"` to use your own image. Transparency ranges from 0 (opaque by default) to 1 (clear) and affects only the standalone terminal body. Output is 2048 × 1080.

Run only trusted, single-line commands. The working directory is temporary, but commands run with your account permissions. Keep secrets out of recordings. By default a failed command raises `CalledProcessError`. Use `check=False` to inspect its return code or `timeout=10` to limit a command to ten seconds.

For the [integrated terminal example](https://github.com/dataprofessor/showflow/blob/master/examples/terminal/demo.py), install VS Code and the desktop dependencies below. Calling `open_editor()` before `open_terminal()` selects VS Code’s Bash terminal on Linux. The cursor hovers over **Toggle Panel** at the top right, clicks it, then clicks the prompt. If the panel is already visible, Showflow keeps it open and selects Terminal when necessary. It checks focus before typing.

For a Linux multi-window project, omit the terminal window name to keep the command in the editor.

```python
from showflow import Recorder

with Recorder("launch", backend="auto") as rec:
    rec.open_editor("app.py", window="code")
    rec.open_terminal()
    rec.run("streamlit run app.py")
    rec.open("http://127.0.0.1:8501", window="app")
```

Install Streamlit in the active environment and start with port 8501 free. Use `rec.open_terminal(window="terminal")` for a separate terminal window.

## Desktop capture

**macOS 15+ preview** — With Screen Recording enabled, `with record_desktop("screen.mp4", display="main"):` records the entire primary display. Close private windows and turn off notifications first. For a shell alone, choose [Apple Terminal](#macos) to limit capture to the dedicated window.

### Linux X11 capture

[The desktop demo script](https://github.com/dataprofessor/showflow/blob/master/examples/live/capture_desktop.py) calls Showflow’s `record_desktop` to capture a local X11 display and its pointer. [chart_demo.py](https://github.com/dataprofessor/showflow/blob/master/examples/live/chart_demo.py) drives the mouse and keyboard. The helper uses fixed coordinates and assumes both apps are already open. Install NumPy with `python -m pip install numpy` for the `background="blue-green"` option. This example sets the gradient, rounded corners and shadows on the disposable display before capture. Omit the option to keep the display unchanged.

`record_desktop(output, *, display, fps=60, scale=1.0)` writes a silent MP4 when the context closes. Choose 30 or 60 fps and a scale above zero up to 1. The demo halves each dimension to produce 2040 × 976 video. Desktop mode records every visible window and does not create an editable browser project.

Only use a **disposable private display**. This script sends real clicks, types text and saves the focused file. The [example app](https://github.com/dataprofessor/showflow/blob/master/examples/live/app.py) ships with the final blue chart. From the repository root, prepare a green copy without modifying your checkout.

```sh
repo="$(pwd)"
work="$(mktemp -d)"
mkdir "$work/daily-visits"
cp examples/live/visits.csv "$work/daily-visits/"
sed 's/#3A8EEE/#22C55E/' examples/live/app.py > "$work/daily-visits/app.py"
cd "$work"
pwd
```

Keep this shell open. In a second shell, start Streamlit from the temporary `daily-visits` directory using the [app setup](#run-the-streamlit-app-from-the-preview). Use the copied app throughout the recording.

- Use an isolated 4080 × 1952 Xvfb screen with XTEST, libX11, libXtst, xwininfo and FFmpeg with x11grab. Set `DEMO_DISPLAY` to its display name and supply its Xauthority file. Leave your normal `DISPLAY` unchanged.
- Place VS Code at (96, 96) and Chrome at (2064, 96), both 1920 × 1760. Open the copy of `app.py` in VS Code and the running app in Chrome. The original scale factors were 3 and 2.7 respectively.
- Check that the six hex digits for green span (974, 1196) to (1188, 1200) in physical pixels. Close banners and notifications. The demo uses a 20 px editor font, 32 px line height, 28 px top padding, no breadcrumbs and no minimap. Adjust the helper for any layout differences. The movement helper uses half-resolution coordinates.
- In the first shell, run `python "$repo/examples/live/capture_desktop.py"` from `$work`, the parent of `daily-visits`. It writes `take.mp4`. To encode your own take, substitute that path for the bundled MP4 in the GIF script.

For a guided workflow with separate editor and browser scenes, see [recording a coding tutorial](features/desktop.md#planning-and-recording-a-coding-tutorial).
