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
def desktop(folder,data,child,scale):
    code=executable('VSCODE_DESKTOP','vscode-desktop/code','code')
    if Path(code).parent.name=='bin' and (Path(code).parents[1]/'code').is_file():
        code=str(Path(code).parents[1]/'code')
    screen=executable('XVFB','screen/usr/bin/Xvfb','Xvfb')
    display=':'+str(100+secrets.randbelow(30000))
    auth=folder.parent/'Xauthority'
    auth.touch(mode=0o600)
    child=dict(child,DISPLAY=display,XAUTHORITY=str(auth))
    subprocess.run(['xauth','-f',str(auth),'add',display,'.',secrets.token_hex(16)],check=True,env=child)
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
    for _ in range(150):
        for page in context.pages:
            if page.url.startswith('vscode-file://vscode-app/') and 'workbench' in page.url:
                page._native=True
                page._metrics=context.new_cdp_session(page)
                page._metrics.send('Emulation.setDeviceMetricsOverride',dict(
                    width=round(1920/UI_SCALE),height=round(1080/UI_SCALE),
                    deviceScaleFactor=scale*UI_SCALE,mobile=False))
                return page
        if context.pages:
            context.pages[0].wait_for_timeout(100)
        else:
            time.sleep(.1)
    raise RuntimeError('No VS Code desktop workbench found')
