"""Capture the official Visual Studio Code Electron workbench in an isolated profile."""
from contextlib import contextmanager
from pathlib import Path
import os
import secrets
import shutil
import signal
import sys
import subprocess
import time


# Rasterize the entire workbench at 150% including menus and sidebar controls.
UI_SCALE=1.5
TOOLS = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"showflow/.tools"


def executable(setting,local,name):
    installed=TOOLS/local
    path=os.environ.get(setting) or (installed if installed.is_file() else shutil.which(name))
    if not path:
        raise RuntimeError(f'Run bash scripts/setup-desktop.sh or configure {setting}')
    return str(Path(path).resolve())


@contextmanager
def desktop(folder,data,child,scale,*,on_display=None,source=None):
    from .backends import editor_path, host
    code = editor_path()
    if not code:
        raise RuntimeError("Install VS Code or set VSCODE_DESKTOP to the desktop executable")
    if host() in ("macos", "windows"):
        with _workbench_process(code, folder, data, child, scale, source=source) as url:
            yield url
        return
    screen=executable('XVFB','screen/usr/bin/Xvfb','Xvfb')
    display=':'+str(100+secrets.randbelow(30000))
    auth=folder.parent/'Xauthority'
    auth.touch(mode=0o600)
    child=dict(child,DISPLAY=display,XAUTHORITY=str(auth))
    cookie=secrets.token_bytes(16)
    subprocess.run(['xauth','-f',str(auth),'add',display,'.',cookie.hex()],check=True,env=child)
    x=subprocess.Popen([screen,display,'-screen','0',f'{1920*scale}x{1080*scale}x24','-auth',str(auth),
                        '-nolisten','tcp','-noreset'],env=child,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if x.poll() is not None:
                raise RuntimeError('Private X display could not start')
            if Path('/tmp/.X11-unix/X'+display[1:]).exists():
                break
            time.sleep(.05)
        with _workbench_process(code, folder, data, child, scale) as url:
            if on_display:
                on_display(display, cookie)
            yield url
    finally:
        x.terminate()
        x.wait()


@contextmanager
def _workbench_process(code, folder, data, child, scale, *, source=None):
    """A new Electron instance with a private profile on the host display."""
    proc = None
    try:
        args=[code,'--user-data-dir='+str(data),'--extensions-dir='+str(folder.parent/'extensions'),
              '--new-window','--disable-extensions','--disable-background-timer-throttling',
              '--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows','--locale=en','--skip-welcome','--skip-release-notes',
              '--remote-debugging-port=0']
        if sys.platform == "darwin":
            # Keep the host compositor at native density. CDP applies the
            # target scale to the workbench alone.
            child = dict(child, VSCODE_CLI="1")
            # The temporary editor profile must not open a login
            # keychain prompt. Scope both flags to this disposable process.
            args.extend(["--use-inmemory-secretstorage", "--use-mock-keychain",
                         "--disable-features=MacWebContentsOcclusion", "--disable-updates"])
        else:
            args.extend(["--disable-gpu", "--force-device-scale-factor="+str(scale*UI_SCALE)])
        args.append(str(folder))
        if sys.platform == "darwin" and source:
            args.append(str(source))
        proc=subprocess.Popen(args,env=child,cwd=folder,start_new_session=os.name=="posix",
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        port=data/'DevToolsActivePort'
        for _ in range(300):
            if proc.poll() is not None:
                raise RuntimeError('VS Code exited before startup. Check VSCODE_DESKTOP.')
            # Windows may expose the file before Electron releases its write lock.
            try:
                lines = port.read_text(encoding="ascii").splitlines()
            except (FileNotFoundError, PermissionError):
                lines = []
            if len(lines) >= 2 and lines[0].isdigit() and 0 < int(lines[0]) <= 65535:
                break
            time.sleep(.1)
        else:
            raise TimeoutError('VS Code did not expose a local workbench')
        yield 'http://127.0.0.1:'+lines[0]
    finally:
        if proc is not None and proc.poll() is None:
            if os.name == "nt":
                # Terminating only Code.exe orphans its agent and leaves the
                # disposable profile locked. Limit cleanup to our own tree.
                taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
                try:
                    subprocess.run([str(taskkill), "/PID", str(proc.pid), "/T", "/F"],
                                   capture_output=True, timeout=10, check=True)
                except (OSError, subprocess.SubprocessError):
                    if proc.poll() is None:
                        proc.kill()
            else:
                proc.terminate()
            try:
                proc.wait(6)
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    os.killpg(proc.pid,signal.SIGKILL)
                else:
                    proc.kill()
                proc.wait()


def _fit_workbench(data, scale, quality):
    """Electron can return host pixels even after a device scale override."""
    from io import BytesIO
    from PIL import Image
    with Image.open(BytesIO(data)) as image:
        height = 1080 * scale
        if image.height == height:
            return data
        # Width changes during a drag. Use the fixed logical height as the
        # sole density reference so the code never stretches horizontally.
        width = round(image.width * height / image.height)
        out = BytesIO()
        image.resize((width, height), Image.Resampling.LANCZOS).save(
            out, "JPEG", quality=quality, subsampling=0)
        return out.getvalue()


def workbench_frame(page, quality):
    if sys.platform == "darwin" and getattr(page, "_native", False):
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        try:
            data = page.screenshot(type="jpeg", quality=quality, caret="initial", timeout=15000)
            return _fit_workbench(data, page._workbench_scale, quality)
        except PlaywrightTimeout as exc:
            raise RuntimeError(
                "VS Code did not produce a frame. Check for macOS dialogs and an active display. "
                "Use a Linux X11 host if the editor remains unavailable."
            ) from exc
    return page.screenshot(type="jpeg", quality=quality)


def workbench(engine,endpoint,scale):
    app=engine.connect_over_cdp(endpoint,timeout=20000)
    context=app.contexts[0]
    # The CDP port can become ready before Electron creates its first page.
    # Keep Playwright dispatching events until the workbench navigates.
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        for page in context.pages:
            if page.url.startswith('vscode-file://vscode-app/') and 'workbench' in page.url:
                if sys.platform == "darwin":
                    page.bring_to_front()
                page._native=True
                page._workbench_scale=scale
                page._metrics=context.new_cdp_session(page)
                page._metrics.send('Emulation.setDeviceMetricsOverride',dict(
                    width=round(1920/UI_SCALE),height=round(1080/UI_SCALE),
                    deviceScaleFactor=scale*UI_SCALE,mobile=False))
                return page
        try:
            context.wait_for_event("page",timeout=100)
        except PlaywrightTimeout:
            pass
    raise RuntimeError('No VS Code desktop workbench found')


@contextmanager
def record_desktop(output, *, display, fps=60, scale=1.0, xauthority=None, draw_mouse=True, provenance=False,
                   windows=None, include_menu_bar=False, wallpaper=None):
    """Record a silent MP4. On Mac, pass IDs from mac_windows to restrict capture.

    Omission of windows records the whole display. Empty selections fail closed.
    An optional local wallpaper image and real menu bar apply to selected windows only.
    """
    import re
    import select
    import threading
    from collections import deque
    from .credentials import child_env

    path = Path(output).absolute()
    from .backends import host
    mac = host() == "macos"
    if mac and (display != "main" or xauthority is not None):
        raise ValueError("Only display='main' is supported on macOS. It records the entire main display.")
    if not mac and not re.fullmatch(r":[0-9]+(?:\.[0-9]+)?", display):
        raise ValueError("Specify a local X11 display such as :99")
    if fps not in (30, 60) or not 0 < scale <= 1 or path.suffix.lower() != ".mp4":
        raise ValueError("Choose MP4, 30 or 60 fps and a scale in (0, 1]")
    if path.exists():
        raise FileExistsError(path)
    mode = "--main-display"
    extra = []
    if windows is not None:
        if not mac:
            raise ValueError("Window selection requires ScreenCaptureKit")
        ids = tuple(windows)
        if (not ids or any(type(i) is not int or not 0 < i < 2**32 for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("Choose distinct window IDs from mac_windows()")
        image = Path(wallpaper).resolve(strict=True) if wallpaper is not None else None
        if image and not image.is_file():
            raise ValueError("Use a local wallpaper image")
        mode = "--windows"
        extra = [",".join(map(str, ids)), "1" if include_menu_bar else "0", str(image or "")]
    elif include_menu_bar or wallpaper is not None:
        raise ValueError("Choose windows before requesting a menu bar or wallpaper")
    path.parent.mkdir(parents=True, exist_ok=True)
    if mac:
        from ._apple_terminal import _swift
        with _swift(mode, path, fps, child_env(), str(float(scale)), str(int(bool(draw_mouse))), *extra):
            yield path
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError("ScreenCaptureKit could not finalize the movie")
        if provenance:
            from .evidence import sidecar
            sidecar(path, dict(version=1, capture_method="screencapturekit", fps=fps,
                               draw_mouse=draw_mouse, scale=scale, selected_windows=len(ids) if extra else None))
        return
    size = f"scale=trunc(iw*{float(scale)}/2)*2:trunc(ih*{float(scale)}/2)*2:flags=bilinear"
    cmd = [
        "ffmpeg", "-n", "-loglevel", "error", "-progress", "pipe:1",
        "-f", "x11grab", "-draw_mouse", "1" if draw_mouse else "0", "-framerate", str(int(fps)),
        "-i", display, "-vf", size, "-c:v", "libx264", "-threads", "3",
        "-fps_mode", "cfr", "-r", str(fps), "-preset", "ultrafast", "-crf", "9", "-pix_fmt", "yuv420p", str(path),
    ]
    env = child_env()
    if xauthority is not None:
        env["XAUTHORITY"] = str(xauthority)
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          env=env) as video:
        reader = None
        try:
            # Wait for the first frame before letting the caller interact.
            if not select.select([video.stdout], [], [], 15)[0]:
                raise TimeoutError("Timed out starting desktop capture")
            if not video.stdout.readline().startswith(b"frame="):
                raise RuntimeError("FFmpeg could not capture the X11 display")
            # Drain progress continuously during long recordings.
            reader = threading.Thread(target=deque, args=(video.stdout, 0))
            reader.start()
            yield path
        finally:
            try:
                video.stdin.write(b"q")
                video.stdin.flush()
            except BrokenPipeError:
                pass
            try:
                video.wait(timeout=20)
            except subprocess.TimeoutExpired:
                video.kill()
                video.wait()
            if reader is not None:
                reader.join()
        if video.returncode:
            raise subprocess.CalledProcessError(video.returncode, cmd)
    if provenance:
        from .evidence import sidecar
        sidecar(path, dict(version=1, capture_method="x11grab", fps=fps,
                           draw_mouse=draw_mouse, scale=scale, selected_windows=len(ids) if extra else None))


def mac_windows(*, titles=False):
    """Enumerate selectable main-display windows on macOS 15+. Titles may be private."""
    import json
    from .credentials import child_env
    if sys.platform != "darwin":
        raise RuntimeError("Window selection requires macOS 15+ and Xcode Command Line Tools")
    cmd = ["xcrun", "swift", str(Path(__file__).with_name("terminal.swift")),
           "--list-windows", "titles" if titles else "ids"]
    return json.loads(subprocess.check_output(cmd, env=child_env(), timeout=90))


def prepare_playback(page, path, *, timeout=15000):
    """Open trusted local MP4 in a background Chromium tab. Call bring_to_front then play."""
    asset = Path(path)
    if asset.is_symlink() or not asset.is_file() or asset.suffix.lower() != ".mp4":
        raise ValueError("Choose a local MP4")
    context = page.context
    session = context.new_cdp_session(page)
    target = None
    try:
        info = session.send("Target.getTargetInfo")["targetInfo"]
        params = {"url": asset.resolve().as_uri(), "background": True}
        if info.get("browserContextId"):
            params["browserContextId"] = info["browserContextId"]
        with context.expect_page(timeout=timeout) as opened:
            target = session.send("Target.createTarget", params)["targetId"]
        tab = opened.value
        probe = context.new_cdp_session(tab)
        try:
            if probe.send("Target.getTargetInfo")["targetInfo"]["targetId"] != target:
                raise RuntimeError("Another tab opened during playback preparation")
        finally:
            probe.detach()
        if tab.url != params["url"]:
            tab.wait_for_url(params["url"], timeout=timeout)
        tab.locator("video").first.wait_for(state="attached", timeout=timeout)
        tab.evaluate("() => { const v = document.querySelector('video'); v.pause(); v.currentTime = 0; }")
        tab.wait_for_function("document.querySelector('video').readyState >= 2",
                              polling=100, timeout=timeout)
        return tab
    except Exception:
        if target:
            session.send("Target.closeTarget", {"targetId": target})
        raise
    finally:
        session.detach()
