"""Side-by-side native VS Code and Streamlit recording for Linux."""
from contextlib import ExitStack
from types import SimpleNamespace
from pathlib import Path
import ctypes as c
import json
import math
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit

from .credentials import child_env
from .desktop import executable, record_desktop


def pointer(display, auth, stack, *, density=2):
    x = c.CDLL("libX11.so.6")
    xt = c.CDLL("libXtst.so.6")
    x.XOpenDisplay.restype = c.c_void_p
    # Supply the private cookie to this connection without changing DISPLAY.
    x.XSetAuthorization(b"MIT-MAGIC-COOKIE-1", 18, auth, len(auth))
    try:
        d = c.c_void_p(x.XOpenDisplay(display.encode()))
    finally:
        x.XSetAuthorization(None, 0, None, 0)
    if d:
        stack.callback(x.XCloseDisplay, d)
    if not d:
        raise RuntimeError("Cannot open the demo display")

    def pos(a, b):
        xt.XTestFakeMotionEvent(d, 0, round(a * density), round(b * density), 0)
        x.XFlush(d)

    def button(state):
        xt.XTestFakeButtonEvent(d, 1, state, 0)
        x.XFlush(d)

    def key(name, state):
        code = x.XKeysymToKeycode(d, x.XStringToKeysym(name.encode()))
        if not code:
            raise ValueError(name)
        xt.XTestFakeKeyEvent(d, code, state, 0)
        x.XFlush(d)

    def press(name, modifier=None):
        if modifier:
            key(modifier, 1)
        key(name, 1)
        time.sleep(.055)
        key(name, 0)
        if modifier:
            key(modifier, 0)

    px, py = 410, 440

    def move(a, b, seconds, arc=0):
        nonlocal px, py
        start = time.monotonic()
        while True:
            p = min(1, (time.monotonic() - start) / seconds)
            u = p * p * (3 - 2 * p)
            pos(px + (a - px) * u, py + (b - py) * u + math.sin(math.pi * u) * arc)
            if p >= 1:
                break
            time.sleep(.005)
        px, py = a, b


    def focus(editor):
        x.XSetInputFocus(d, editor, 2, 0)
        pos(px, py)
    # The layout manager, not the underlying editor, owns border drags.
    # Query the private display so only observed button-down motion resizes it.
    from contextlib import contextmanager
    x.XDefaultRootWindow.restype = c.c_ulong
    root = c.c_ulong(x.XDefaultRootWindow(d))

    @contextmanager
    def capture():
        if x.XGrabPointer(d,root,0,0,1,1,0,0,0):
            raise RuntimeError("Cannot grab the layout pointer")
        try:
            yield
        finally:
            button(0)
            x.XUngrabPointer(d,0)
            x.XSync(d,0)

    def sample(a,b,held):
        pos(a,b)
        windows = [c.c_ulong(), c.c_ulong()]
        coords = [c.c_int() for _ in range(4)]
        mask = c.c_uint()
        if not x.XQueryPointer(d,root,*(c.byref(v) for v in [*windows,*coords,mask])):
            raise RuntimeError("Layout pointer left the private display")
        if bool(mask.value & 0x100) != held:
            raise RuntimeError("Unexpected mouse button state during layout")
        return tuple(round(v.value/density) for v in coords[:2])

    return SimpleNamespace(move=move, button=button, press=press, focus=focus,
                           capture=capture, sample=sample)

def wait_for(test, label, timeout=25):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := test():
            return result
        time.sleep(.1)
    raise TimeoutError(label)


def stop(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(4)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


SETTINGS = {'breadcrumbs.enabled': False,
 'chat.disableAIFeatures': True,
 'editor.colorDecorators': False,
 'editor.fontSize': 20,
 'editor.hover.enabled': 'off',
 'editor.lineHeight': 32,
 'editor.minimap.enabled': False,
 'editor.occurrencesHighlight': 'off',
 'editor.padding.top': 28,
 'editor.quickSuggestions': {'comments': 'off',
                             'other': 'off',
                             'strings': 'off'},
 'editor.selectionHighlight': False,
 'editor.stickyScroll.enabled': False,
 'editor.suggestOnTriggerCharacters': False,
 'extensions.autoCheckUpdates': False,
 'extensions.autoUpdate': 'off',
 'git.enabled': False,
 'telemetry.telemetryLevel': 'off',
 'update.mode': 'none',
 'window.menuBarVisibility': 'compact',
 'window.restoreWindows': 'none',
 'window.titleBarStyle': 'custom',
 'workbench.colorTheme': 'Dark Modern',
 'workbench.secondarySideBar.defaultVisibility': 'hidden',
 'workbench.startupEditor': 'none',
 'workbench.tips.enabled': False}

class Studio:
    def __init__(self, pw, root, fps, environment="macos"):
        self.environment = environment
        self.backdrop = self.terminal_background = None
        self.terminal_transparency = 0.0
        self.pw, self.root, self.fps = pw, root, fps
        self.stack = ExitStack()
        self.env = child_env()
        self.state = 'new'

    def require(self, state):
        if self.state != state:
            raise RuntimeError(f"Expected desktop state {state}, got {self.state}")

    def launch(self, *args, cwd=None):
        proc = subprocess.Popen(args, cwd=cwd or self.tmp, env=self.env,
                                start_new_session=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        self.stack.callback(stop, proc)
        return proc

    def editor(self, path):
        source = Path(path).resolve(strict=True)
        self._screen("4080x1952")
        self.file = self.work/source.name
        shutil.copyfile(source, self.file)
        for data in source.parent.glob('*.csv'):
            if not data.is_symlink():
                shutil.copyfile(data, self.work/data.name)
        profile = self.tmp/'code'
        (profile/'User').mkdir(parents=True)
        (profile/'User/settings.json').write_text(json.dumps({
            **SETTINGS, "security.workspace.trust.banner":"never",
            "extensions.ignoreRecommendations": True,
            "terminal.integrated.cwd": str(self.work),
            "terminal.integrated.profiles.linux": {"Bash": {
                "path": "/usr/bin/script", "args": [
                    "-qefc", "env PS1='$ ' /bin/bash --noprofile --norc",
                    str(self.transcript)]}},
            "terminal.integrated.defaultProfile.linux": "Bash",
            "terminal.integrated.env.linux": {
                "HISTFILE": "/dev/null", "PS1": "$ ", "PATH": self.env["PATH"],
                # Bash emits invisible OSC 133 command boundaries in its PTY.
                "PS0": r"\e]133;C\a",
                "PROMPT_COMMAND": r"""printf '\033]133;D;%s\007' "$?" """},
            "terminal.integrated.shellIntegration.enabled": False,
            "terminal.integrated.enablePersistentSessions": False,
            "terminal.integrated.gpuAcceleration": "off",
            "terminal.integrated.fontSize": 17,
        }))
        code = executable('VSCODE_DESKTOP','vscode-desktop/code','code')
        self.launch(code, '--user-data-dir='+str(profile),'--extensions-dir='+str(self.tmp/'ext'),
                    '--disable-extensions','--disable-gpu','--skip-welcome','--skip-release-notes',
                    '--remote-debugging-port=0','--force-device-scale-factor=3',self.file)
        self.vs = self.connect(profile, 'vscode-file:')
        self.vs.locator('.view-lines .view-line').first.wait_for()
        self.state = 'editor'

    def connect(self, profile, prefix):
        port = profile/'DevToolsActivePort'
        number = wait_for(lambda: port.exists() and port.read_text().splitlines(), 'CDP')[0]
        app = self.pw.chromium.connect_over_cdp('http://127.0.0.1:'+number)
        # Pump Playwright events while Electron navigates from its blank startup tab.
        def find_page():
            pages = app.contexts[0].pages
            if not pages:
                app.contexts[0].wait_for_event("page", timeout=15000)
                pages = app.contexts[0].pages
            pages[0].wait_for_timeout(100)
            return next((p for p in pages if p.url.startswith(prefix)), None)
        return wait_for(find_page, prefix)

    def run(self, command):
        self.require('editor')
        args = shlex.split(command)
        if args != ['streamlit','run',self.file.name]:
            raise ValueError('Use streamlit run followed by the open Python file name')
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind(('127.0.0.1',8501))
        proc = self.launch(*args,'--server.address=127.0.0.1','--server.port=8501',
                           '--server.headless=true','--server.runOnSave=true',
                           '--browser.gatherUsageStats=false','--theme.base=dark',cwd=self.work)
        def ready():
            if proc.poll() is not None:
                raise RuntimeError('Streamlit failed to start')
            try:
                with urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=1) as r:
                    return r.status == 200
            except OSError:
                return False
        wait_for(ready, 'Streamlit health check')
        self.state = 'server'

    def open(self, url):
        self.require('server')
        parsed = urlsplit(url)
        if parsed.scheme != 'http' or parsed.hostname not in ('localhost','127.0.0.1') or parsed.port != 8501:
            raise ValueError('Use the local Streamlit server on port 8501')
        profile = self.tmp/'chrome'
        (profile/'Default').mkdir(parents=True)
        (profile/'Default/Preferences').write_text('{"browser":{"theme":{"color_scheme":2,"color_scheme2":2}},"extensions":{"theme":{"system_theme":0}}}')
        self.launch(executable('SHOWFLOW_CHROME','chrome/chrome','chromium'),
                    '--user-data-dir='+str(profile),'--disable-infobars','--no-first-run',
                    '--no-default-browser-check','--disable-gpu','--disable-background-networking',
                    '--disable-sync','--disable-default-apps','--force-dark-mode','--enable-features=WebUIDarkMode',
                    '--force-device-scale-factor=2.7','--window-size=710,652','--window-position=764,36',
                    '--remote-debugging-port=0','about:blank')
        self.page = self.connect(profile, 'about:blank')
        self.page.goto(url)
        self.page.locator('[aria-roledescription=bar]').first.wait_for(timeout=20000)
        self.state = 'browser'

    def layout(self, mode):
        self.require('browser')
        if mode != 'side-by-side':
            raise ValueError('Choose side-by-side')
        self._arrange(True)
        self._record()

    def _arrange(self, browser_window):
        tree = subprocess.check_output(['xwininfo','-root','-tree'], env=self.env,text=True)
        def win(name):
            return int(next(row.split()[0] for row in tree.splitlines() if name in row),16)
        editor = win('Visual Studio Code')
        browser = win('Streamlit - ') if browser_window else 0
        import sys
        subprocess.run([sys.executable,Path(__file__).with_name('_stage.py'),str(editor),str(browser),self.environment],
                       env=self.env,check=True)
        self.vs.wait_for_timeout(900)
        self.vs.evaluate("""() => {
          for (const e of document.querySelectorAll('.part.banner .codicon-close, .notifications-toasts .codicon-notifications-clear, .notifications-toasts .codicon-close')) e.click()
        }""")
        self.mouse = pointer(self.display, self.cookie, self.stack)
        self.mouse.focus(editor)
        self.vs.wait_for_timeout(850)
    def _record(self):
        self.video = self.root/'desktop.mp4'
        self.stack.enter_context(record_desktop(self.video,display=self.display,fps=self.fps,
                                                scale=.5,xauthority=self.auth,draw_mouse=not hasattr(self,"window")))
        self.state = 'recording'
        time.sleep(.30)

    def replace(self, old, new):
        self.require('recording')
        text = self.file.read_text()
        if not old or text.count(old) != 1 or not new.isascii():
            raise ValueError('Use a unique text match and ASCII replacement')
        self.expected = text.replace(old,new)
        prefix = os.path.commonprefix([old,new])
        if len(prefix) < min(len(old),len(new)) and text.count(old[len(prefix):]) == 1:
            old, new = old[len(prefix):], new[len(prefix):]
        if not new.isalnum() or old == new:
            raise ValueError("Choose distinct text with an alphanumeric replacement")
        bounds = self.vs.evaluate("""needle => {
          for (const line of document.querySelectorAll('.view-lines .view-line')) {
            const start = line.textContent.replaceAll('\u00a0',' ').indexOf(needle);
            if (start < 0) continue;
            const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
            let offset=0, range=document.createRange();
            while(walker.nextNode()) {
              let node=walker.currentNode, end=offset+node.length;
              if (offset<=start && start<end) range.setStart(node,start-offset);
              if (end>=start+needle.length) {
                range.setEnd(node,start+needle.length-offset);
                const r=range.getBoundingClientRect();
                return [r.left,r.right,(r.top+r.bottom)/2].map(v=>(96+v*devicePixelRatio)/2);
              }
              offset=end;
            }
          }
        }""",old)
        if not bounds:
            raise ValueError('Text is outside visible editor')
        left,right,y=bounds
        m=self.mouse
        m.move(left+.5,y-1,.95,-18)
        time.sleep(.22)
        m.button(1)
        try:
            time.sleep(.1)
            m.move(right-.5,y+1,.62,-2)
            time.sleep(.09)
        finally:
            m.button(0)
        time.sleep(.55)
        m.move(right+67,y+37,.4,8)
        for i,char in enumerate(new):
            m.press(char.lower(), 'Shift_L' if char.isupper() else None)
            time.sleep(.42 if i==len(new)-1 else [.13,.21,.18,.11,.1][i%5])

    def save(self):
        self.require('recording')
        if not hasattr(self,'expected'):
            raise RuntimeError('Replace text before saving')
        self.mouse.press('s','Control_L')
        wait_for(lambda:self.file.read_text()==self.expected,'Saved file differs from requested edit',3)
        self.page.wait_for_timeout(2750)
        self.page.locator('[data-testid="stStatusWidget"]').wait_for(state='hidden',timeout=15000)
        self.page.locator('[aria-roledescription=bar]').first.wait_for(timeout=20000)

    def hover(self, target):
        self.require('recording')
        point = self.page.evaluate("""([label,fraction]) => {
          const bars = Array.from(document.querySelectorAll('[aria-roledescription=bar]'));
          const matches = bars.filter(b => b.getAttribute('aria-label').split(';').some(
            pair => pair.slice(pair.indexOf(':')+1).trim() === label));
          if (matches.length !== 1) return null;
          const r = matches[0].getBoundingClientRect(), d=devicePixelRatio;
          return [(2064+(r.left+r.width/2)*d)/2,
                  (96+(outerHeight-innerHeight+r.top+r.height*fraction)*d)/2];
        }""",[target, .56 if getattr(self,'hovered',False) else .28])
        if not point:
            raise ValueError(f'No chart bar labelled {target!r}')
        far=not getattr(self,'hovered',False)
        self.mouse.move(*point,1.45 if far else .85,-64 if far else 20)
        self.page.wait_for_timeout(1800 if far else 1150)
        self.hovered=True

    def close(self, kind, error, tb):
        try:
            self.stack.__exit__(kind,error,tb)
        finally:
            if kind is None:
                self.require('recording')
                self.state='finished'

    def export(self, output):
        self.require('finished')
        path=Path(output)
        if path.suffix.lower()!='.mp4':
            raise ValueError('Desktop recordings export as MP4')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as out, self.video.open('rb') as src:
            shutil.copyfileobj(src,out)
        return path

    def terminal(self):
        """Open integrated Bash in the disposable VS Code profile and record focus."""
        from playwright.sync_api import expect
        self.require('editor')
        if not Path("/usr/bin/script").is_file():
            raise RuntimeError("Install util-linux script for the Bash recorder")
        self._arrange(False)
        page = self.vs
        page.keyboard.press("Control+-")
        page.wait_for_timeout(500)
        page.keyboard.press("Control+Backquote")
        screen = page.locator(".xterm-screen:visible").first
        dialog = page.locator(".monaco-dialog-box").filter(has_text="Creating a terminal process")
        screen.or_(dialog).first.wait_for(timeout=12000)
        if dialog.is_visible():
            dialog.get_by_text("Trust Workspace & Continue",exact=True).click(timeout=4000)
        self.rows = screen.locator(".xterm-rows")
        self.field = screen.locator(".xterm-helper-textarea")
        expect(self.rows).to_contain_text("$", timeout=10000)
        wait_for(lambda: b"\x1b]133;D;" in self.transcript.read_bytes(), "Bash prompt", 5)
        page.keyboard.press("Control+1")
        expect(self.field).not_to_be_focused()
        page.wait_for_timeout(600)
        page.evaluate("""() => {
          for (const e of document.querySelectorAll('.notifications-toasts .codicon-notifications-clear, .notifications-toasts .codicon-close')) e.click()
        }""")
        # Leave enough terminal rows for the entire short transcript.
        panel = page.locator(".part.panel:visible").first.bounding_box()
        handles = page.locator(".monaco-sash.horizontal:visible").evaluate_all(
            "els => els.map(el => el.getBoundingClientRect().toJSON()).filter(r => r.width>200)")
        if handles:
            handle = min(handles,key=lambda r: abs(r["y"]-panel["y"]))
            mid = handle["x"] + handle["width"]/2
            top = handle["y"] + handle["height"]/2
            page.mouse.move(mid, top)
            page.mouse.down()
            try:
                page.mouse.move(mid, top-48, steps=10)
            finally:
                page.mouse.up()
            page.wait_for_timeout(500)
        x,y = screen.evaluate("""el => {
            const r = el.getBoundingClientRect();
            const x = r.left + 82, y = r.top + 14;
            if (!el.contains(document.elementFromPoint(x,y))) throw Error("Terminal covered");
            return [(96+x*devicePixelRatio)/2,(96+y*devicePixelRatio)/2]
        }""")
        self._record()
        m = self.mouse
        m.move(x, y, 1.0, 22)
        time.sleep(.16)
        m.button(1)
        try:
            time.sleep(.09)
        finally:
            m.button(0)
        expect(self.field).to_be_focused(timeout=3000)
        m.move(x+320, y+36, .62, -18)
        time.sleep(.35)

    def command(self, command, *, check=True, timeout=30):
        """Type a trusted single-line command, then wait for Bash's next prompt."""
        from playwright.sync_api import expect
        from .gestures import cadence
        self.require("recording")
        if not command.strip() or not command.isprintable() or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Use one printable command and a positive timeout")
        if getattr(self, "blocked", False):
            raise RuntimeError("Shell did not recover. Start a new terminal session.")
        offset = self.transcript.stat().st_size
        native = hasattr(self, "window")
        if native:
            for letter, delay in zip(command, cadence(command, 115, 17)):
                self._send(letter.encode())
                time.sleep(max(.035, delay))
            time.sleep(.21)
            self._send(b"\r")
        else:
            expect(self.field).to_be_focused(timeout=1500)
            for letter, delay in zip(command, cadence(command, 115, 17)):
                self.vs.keyboard.type(letter)
                self.vs.wait_for_timeout(max(35, delay*1000))
            expect(self.rows).to_contain_text(command, timeout=3000)
            expect(self.field).to_be_focused(timeout=1500)
            self.vs.wait_for_timeout(210)
            self.vs.keyboard.press("Enter")

        def result():
            with self.transcript.open("rb") as stream:
                stream.seek(offset)
                raw = stream.read()
            end = re.search(rb"\x1b\]133;D;(\d+)\x07", raw)
            if end:
                _, marker, output = raw[:end.start()].partition(b"\x1b]133;C\x07")
                return int(end.group(1)), marker, output

        try:
            code, marker, raw = wait_for(result, "Command timed out", timeout)
        except TimeoutError:
            self.blocked = True
            if native:
                self._send(b"\x03")
            else:
                expect(self.field).to_be_focused(timeout=1500)
                self.vs.keyboard.press("Control+c")
            wait_for(result, "Shell did not return after Ctrl+C", 4)
            self.blocked = False
            time.sleep(.5)
            raise
        if not marker:
            raise RuntimeError("Missing shell command boundary")
        time.sleep(1.2)
        output = raw.decode(errors="replace").replace("\r\n", "\n").removesuffix("\n")
        completed = subprocess.CompletedProcess(command, code, stdout=output)
        if check:
            completed.check_returncode()
        return completed

    def _screen(self, size):
        self.tmp = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.work = self.tmp/'work'
        self.work.mkdir()
        self.display = f":{1000+secrets.randbelow(28000)}"
        self.auth = self.tmp/'auth'
        self.auth.touch(mode=0o600)
        self.env.update(DISPLAY=self.display, XAUTHORITY=str(self.auth), GTK_THEME='Adwaita:dark')
        self.cookie = secrets.token_bytes(16)
        subprocess.run(['xauth', '-f', self.auth, 'add', self.display, '.', self.cookie.hex()],
                       check=True, env=self.env)
        server = self.launch(executable('XVFB','screen/usr/bin/Xvfb','Xvfb'), self.display,
                             '-screen','0',size+'x24','-auth',self.auth,'-nolisten','tcp','-noreset')
        wait_for(lambda: Path('/tmp/.X11-unix/X'+self.display[1:]).exists(), 'Xvfb')
        if server.poll() is not None:
            raise RuntimeError("Cannot start Xvfb")
        self.transcript = self.tmp/'terminal-session'
        self.transcript.touch(mode=0o600)

    def _send(self, data):
        if hasattr(self, "mac_input"):
            self.mac_input.write(data)
            return
        self.window.stdin.write(data)
        self.window.stdin.flush()

    def standalone(self, shell, *, lesson_folder=None, crop=None):
        if shell not in ("zsh", "bash"):
            raise ValueError("Choose zsh or bash")
        if sys.platform == "darwin":
            if self.environment != "macos":
                raise ValueError("Apple Terminal requires environment='macos'")
            if shell != "zsh":
                raise ValueError("Apple Terminal requires zsh")
            from ._apple_terminal import capture
            self.stack.enter_context(capture(self))
            self.state = "recording"
            return
        self._screen("4096x2160")
        if lesson_folder is not None:
            self.work = lesson_folder
        self.env.update(HOME=str(self.work), ZDOTDIR=str(self.tmp), SHELL="/bin/sh",
                        HISTFILE="/dev/null", GDK_BACKEND="x11", GDK_SCALE="1",
                        PS0=r"\e]133;C\a", PROMPT_COMMAND=r"""printf '\033]133;D;%s\007' "$?" """)
        (self.tmp/'.zshrc').write_text(r"""
unsetopt PROMPT_SP
PROMPT='demo@studio ~ %% '
preexec() { printf '\033]133;C\007' }
precmd() { printf '\033]133;D;%s\007' "$?" }
""")
        if self.environment == "ubuntu":
            with (self.tmp/'.zshrc').open('a') as rc:
                rc.write("PROMPT='demo@ubuntu:~%% '\n")
        if self.backdrop:
            from .layout import wallpaper, window_shadow
            wall = self.tmp/'wallpaper.png'
            canvas = wallpaper(self.backdrop, (2048,1080))
            # Match the Cairo frame and bake the shadow once per recording.
            original = canvas.copy() if self.terminal_transparency else None
            mask = window_shadow(canvas, (86,58,1961,971), 14 if self.environment == 'ubuntu' else 26)
            if original is not None:
                canvas.paste(original, (0,0), mask)
            canvas.save(wall)
            self.env['SHOWFLOW_TERMINAL_WALL'] = str(wall)
        else:
            self.env.pop('SHOWFLOW_TERMINAL_WALL', None)
        self.env['SHOWFLOW_TERMINAL_TRANSPARENCY'] = str(self.terminal_transparency)
        self.env['SHOWFLOW_TERMINAL_COLOR'] = self.terminal_background or ''
        self.window = subprocess.Popen([
            '/usr/bin/python3',Path(__file__).with_name('_terminal_window.py'),
            shell,str(self.transcript),self.environment,*map(str, crop or ())],cwd=self.work,env=self.env,stdin=subprocess.PIPE,bufsize=0,
            start_new_session=True)
        self.stack.callback(self.window.stdin.close)
        self.stack.callback(stop, self.window)
        def ready():
            if self.window.poll() is not None:
                raise RuntimeError("Standalone terminal failed to start")
            return b"\x1b]133;D;" in self.transcript.read_bytes()
        wait_for(ready, "Waiting for shell prompt", 10)
        time.sleep(.7)
        if lesson_folder is not None:
            return
        self._record()
        time.sleep(.55)
