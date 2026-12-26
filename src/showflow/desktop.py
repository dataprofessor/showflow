"""Capture the official Visual Studio Code Electron workbench on a private X display."""
from contextlib import contextmanager
from pathlib import Path
import os
import secrets
import shutil
import signal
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
def desktop(folder,data,child,scale,*,on_display=None):
    code=executable('VSCODE_DESKTOP','vscode-desktop/code','code')
    if Path(code).parent.name=='bin' and (Path(code).parents[1]/'code').is_file():
        code=str(Path(code).parents[1]/'code')
    screen=executable('XVFB','screen/usr/bin/Xvfb','Xvfb')
    display=':'+str(100+secrets.randbelow(30000))
    auth=folder.parent/'Xauthority'
    auth.touch(mode=0o600)
    child=dict(child,DISPLAY=display,XAUTHORITY=str(auth))
    cookie=secrets.token_bytes(16)
    subprocess.run(['xauth','-f',str(auth),'add',display,'.',cookie.hex()],check=True,env=child)
    x=subprocess.Popen([screen,display,'-screen','0',f'{1920*scale}x{1080*scale}x24','-auth',str(auth),
                        '-nolisten','tcp','-noreset'],env=child,stderr=subprocess.DEVNULL)
    proc=None
    try:
        for _ in range(100):
            if x.poll() is not None:
                raise RuntimeError('Private X display could not start')
            if Path('/tmp/.X11-unix/X'+display[1:]).exists():
                break
            time.sleep(.05)
        args=[code,'--user-data-dir='+str(data),'--extensions-dir='+str(folder.parent/'extensions'),
              '--disable-extensions','--disable-gpu','--skip-welcome','--skip-release-notes',
              '--remote-debugging-port=0','--force-device-scale-factor='+str(scale*UI_SCALE),str(folder)]
        proc=subprocess.Popen(args,env=child,cwd=folder,start_new_session=True,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        port=data/'DevToolsActivePort'
        for _ in range(300):
            if proc.poll() is not None:
                raise RuntimeError('VS Code exited before startup. Check VSCODE_DESKTOP.')
            if port.is_file() and port.read_text().strip():
                break
            time.sleep(.1)
        else:
            raise TimeoutError('VS Code did not expose a local workbench')
        if on_display:
            on_display(display, cookie)
        yield 'http://127.0.0.1:'+str(int(port.read_text().splitlines()[0]))
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(6)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()
        x.terminate()
        x.wait()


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
                page._native=True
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
def record_desktop(output, *, display, fps=60, scale=1.0, xauthority=None, draw_mouse=True, provenance=False):
    """Record a whole local X11 display, including its pointer, to a silent MP4."""
    import re
    import select
    import threading
    from collections import deque
    from .credentials import child_env

    path = Path(output).absolute()
    if not re.fullmatch(r":[0-9]+(?:\.[0-9]+)?", display):
        raise ValueError("Specify a local X11 display such as :99")
    if fps not in (30, 60) or not 0 < scale <= 1 or path.suffix.lower() != ".mp4":
        raise ValueError("Choose MP4, 30 or 60 fps and a scale in (0, 1]")
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    size = f"scale=trunc(iw*{float(scale)}/2)*2:trunc(ih*{float(scale)}/2)*2:flags=bilinear"
    cmd = [
        "ffmpeg", "-n", "-loglevel", "error", "-progress", "pipe:1",
        "-f", "x11grab", "-draw_mouse", "1" if draw_mouse else "0", "-framerate", str(int(fps)),
        "-i", display, "-vf", size, "-c:v", "libx264", "-threads", "3",
        "-preset", "ultrafast", "-crf", "9", "-pix_fmt", "yuv420p", str(path),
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
                           draw_mouse=draw_mouse, scale=scale))
