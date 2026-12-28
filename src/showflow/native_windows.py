"""Named desktop windows sharing a disposable working directory."""
from contextlib import contextmanager
from pathlib import Path
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

from . import gestures, keysound
from .backends import host
from .desktop import desktop, workbench, UI_SCALE
from .editor_selection import bounds
from .privacy import scrub
from .record import trajectory
from .studio import SETTINGS, bash_profile, pointer, wait_for
from .teaching import labels
from .terminal_lesson import TerminalLesson


@contextmanager
def _workspace_directory():
    directory = tempfile.TemporaryDirectory()
    try:
        yield directory.name
    finally:
        # Windows can release child process file handles asynchronously.
        deadline = time.monotonic() + 5
        while True:
            try:
                directory.cleanup()
                break
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32) or time.monotonic() >= deadline:
                    raise
                time.sleep(.1)


class Workspace:
    def __init__(self,rec):
        self.rec=rec
        self.root=Path(rec.stack.enter_context(_workspace_directory()))
        self.folder=self.root/'workspace'/rec.workspace_name
        self.folder.mkdir(parents=True)
        self.windows={}
        self.env=dict(HOME=str(self.root),LANG="C.UTF-8",PATH=os.environ["PATH"],
                      HISTFILE="/dev/null",SHELL="/bin/bash",USER="lesson")
        for key in ("XVFB", "GI_TYPELIB_PATH", "XDG_DATA_DIRS", "TMPDIR", "LANG",
                    "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "PATHEXT"):
            if key in os.environ:
                self.env[key]=os.environ[key]

        if host() == "windows":
            for key in ("USERPROFILE", "APPDATA", "LOCALAPPDATA"):
                self.env[key] = str(self.root)
        if host() in ("windows", "macos"):
            self.env["LANG"] = "en_US.UTF-8"

    def editor(self,name,path,assets=()):
        source=Path(path).resolve(strict=True)
        if not source.is_file() or not re.fullmatch(r"[\w.-]+",source.name):
            raise ValueError("Choose a simple source filename")
        text=source.read_text()
        if scrub(text)!=text:
            raise ValueError("Remove credentials from the source before capture")
        folder=self.folder
        if (folder/source.name).exists():
            raise ValueError("Return to the existing editor with switch_window")
        inputs = new_outputs(folder, assets)
        for target in inputs:
            f = source.parent / target.name
            if f.is_symlink() or not f.is_file() or f.suffix.lower() not in {".mp4", ".mov", ".wav", ".png", ".jpg", ".webm", ".csv"}:
                raise ValueError("Use existing sibling media files or CSV inputs")
        siblings = [source.parent / item.name for item in inputs] if inputs else source.parent.glob("*.csv")
        for f in [source, *siblings]:
            if not f.is_symlink() and not (folder/f.name).exists():
                shutil.copyfile(f,folder/f.name)
        data=self.root/name/"profile"
        (data/"User").mkdir(parents=True)
        settings={**SETTINGS,"breadcrumbs.enabled":True,"workbench.iconTheme":"vs-seti","editor.autoIndent":"none","editor.autoClosingBrackets":"never",
                  "editor.autoClosingQuotes":"never","editor.formatOnType":False,
                  "editor.wordBasedSuggestions":"off","editor.dragAndDrop":False,
                  "extensions.ignoreRecommendations":True,"security.workspace.trust.banner":"never"}
        if assets:
            settings["editor.wordWrap"] = "on"
        transcript = data / "terminal-session"
        if host() == "linux":
            transcript.touch(mode=0o600)
            settings["security.workspace.trust.startupPrompt"] = "always"
            settings.update(bash_profile(folder, transcript, self.env["PATH"]))
            settings["terminal.integrated.env.linux"].update(
                STREAMLIT_SERVER_HEADLESS="true", STREAMLIT_SERVER_ADDRESS="127.0.0.1",
                STREAMLIT_SERVER_RUN_ON_SAVE="true", STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
        if host() == "macos":
            settings.update({"security.workspace.trust.startupPrompt": "never",
                             "window.openFilesInNewWindow": "off", "update.mode": "none",
                             "telemetry.telemetryLevel": "off"})
        if self.rec.cap.toolbar.theme=="light":
            settings["workbench.colorTheme"]="Default Light Modern"
        (data/"User/settings.json").write_text(json.dumps(settings))
        def bind(display, cookie):
            nonlocal mouse
            mouse = lambda: pointer(display, cookie, self.rec.stack, density=self.rec.scale)
        mouse = None
        url=self.rec.stack.enter_context(desktop(folder,data,self.env,self.rec.scale,on_display=bind,
                                                 source=folder/source.name))
        page=workbench(self.rec._pw.chromium,url,self.rec.scale)
        item=page.locator('.explorer-viewlet').get_by_text(source.name,exact=True).first
        if host() == "macos":
            tab = page.locator(".part.editor .tab.active").filter(has_text=source.name).first
            tab.wait_for(timeout=30000)
        else:
            item.wait_for(timeout=20000)
            page.wait_for_timeout(1500)
            dialog=page.locator(".monaco-dialog-box")
            if host() == "linux":
                from playwright.sync_api import TimeoutError as PlaywrightTimeout
                try:
                    dialog.wait_for(state="visible", timeout=4000)
                except PlaywrightTimeout:
                    pass
            if dialog.is_visible() and folder.name in dialog.inner_text():
                dialog.get_by_text("Yes, I trust the authors",exact=False).first.click()
            item.dblclick(timeout=6000)
        page.locator(".monaco-editor .view-line").first.wait_for()
        page.wait_for_timeout(800)
        page.keyboard.press("Escape")
        if host() == "macos":
            notice = page.locator(".notification-toast").filter(has_text="All installed extensions are temporarily disabled")
            if notice.count() == 1 and notice.is_visible():
                notice.hover()
                close = notice.locator(".codicon-notifications-clear, .codicon-close").first
                if close.is_visible():
                    close.click()
                    notice.wait_for(state="hidden", timeout=3000)
        if self.rec.environment == "macos":
            from .macdesk import style_editor
            style_editor(page)
        self.windows[name]=Editor(self.rec,page,folder/source.name,text)
        self.windows[name].transcript = transcript
        if mouse is None:
            # Read pointer events in a separate, private browser input context.
            # No global mouse hooks or keystrokes sent to the foreground app.
            from .paired import LayoutPointer
            mouse = lambda: LayoutPointer(self.rec._windows["main"][0].context.browser)
        self.windows[name].layout_pointer = mouse

    def terminal(self,name,env,shell):
        child=dict(self.env,STREAMLIT_SERVER_HEADLESS="true",STREAMLIT_SERVER_ADDRESS="127.0.0.1",
                   STREAMLIT_SERVER_RUN_ON_SAVE="true",STREAMLIT_BROWSER_GATHER_USAGE_STATS="false",
                   STREAMLIT_THEME_BASE="light" if self.rec.cap.toolbar.theme=="light" else "dark")
        if env:
            bindir=Path(env).resolve(strict=True)/"bin"
            if not (bindir/"python").exists():
                raise ValueError("Choose a prepared Python environment")
            child["PATH"]=str(bindir)+os.pathsep+child["PATH"]
        if self.rec.backend == "screencapturekit":
            from ._apple_terminal import named_terminal
            lesson = self.rec.stack.enter_context(named_terminal(self.folder, child, self.rec.scale))
        else:
            lesson=self.rec.stack.enter_context(TerminalLesson(self.folder,child,self.rec.scale,
                                                               self.rec.environment,shell=shell))
        self.windows[name]=Terminal(self.rec,lesson)


class Native:
    def __init__(self,rec):
        self.rec=rec
        self.cap=rec.cap
        self.xy=(460,320)

    @contextmanager
    def scene(self,action,*,caption="",narration=None,stage=None,hold=None,sync=None,cue=None):
        rec,c=self.rec,self.cap
        rec._check()
        rec.guard.require_result()
        stages=labels(rec.teaching,stage)
        if rec.teaching and rec.teaching.grounding=="strict" and not rec._reference:
            raise ValueError("Check official documentation before recording")
        if sync is None and rec.export_defaults.get("sync")=="auto":
            sync="auto"
        if sync not in (None,"scene","settled","action","auto"):
            raise ValueError("Invalid scene sync")
        if hold=="auto":
            hold=None
        if hold is not None:
            from .pacing import duration
            duration(hold)
        if cue and (action!="code_selection" or not rec.voice or not narration):
            raise ValueError("Use a spoken cue with a narrated editor selection")
        rec._plan_line(narration,cue=cue)
        start=c.key_start=c.elapsed
        c.keystrokes=[]
        g=dict(action=action,role=self.surface,event=0)
        if self.surface=="terminal":
            g["box"]=[.01,.05,.78,.32]
        try:
            yield g
            if self.surface == "editor":
                from .consistency import editor_metrics
                metrics = g["window_metrics"] = editor_metrics(self.page)
                if rec._pair and action != "layout":
                    g["browser_left"] = rec._pair.left + 20
                    metrics["overflow"] = rec._pair.page.evaluate(
                        "document.documentElement.scrollWidth > innerWidth + 2")
            g["settled_at"]=c.elapsed-start
            c.hold(self.snap(),1.25 if hold is None else hold)
            c.chapters.append((start,c.elapsed,caption if c.captions else ""))
            rec.guard.events.append(dict(action=action,outcome=g.get("proof","captured window")))
            rec._save(action,caption,narration,g,stages)
            shot=rec.writer.shots[-1]
            if sync is not None:
                shot.update(sync=sync)
            shot.update(native=True,surface=self.surface,window_title=self.title,explicit_hold=hold is not None)
            if rec._pair:
                shot.update(camera=1, paired_window=list(rec._windows).index(rec._pair.browser_name))
            if self.surface=="terminal":
                shot.update(terminal_mode="standalone",camera=1)
            if g.get("proof"):
                rec._proof[str(len(rec.writer.shots))]=g["proof"]
        except Exception:
            rec.guard.failed=True
            raise

    def overview(self,**options):
        with self.scene("show",**options):
            self.cap.hold(self.snap(),.28)

    def move(self,end,drag=False, *, cursor=None):
        rec,c=self.rec,self.cap
        opts=gestures.settings(rec.plan,{},len(rec.writer.shots))
        path=list(trajectory(*self.xy,*end,1,rec.plan["cursor_speed"],c.fps,
                             0 if drag else opts["curve"],0 if drag else opts["overshoot"],opts["approach"]))
        image=self.snap()
        for i,(x,y) in enumerate(path or [end]):
            if self.surface=="editor":
                self.page.mouse.move(x/self.factor,y/self.factor)
            if drag and (i%3==0 or i==len(path)-1):
                image=self.snap()
            shape = "arrow" if self.rec._pair and not drag and i < len(path)-3 else "text"
            if cursor:
                shape = cursor if i >= len(path)-3 else "arrow"
            c.cursor_overrides[len(c.timeline)]=(round(x*c.scale),round(y*c.scale),shape)
            c.hold(image,1/c.fps)
        self.xy=end
        self.pointer_shape=shape


def new_outputs(root, names):
    """Only new, direct children of the disposable workspace can be verified."""
    if isinstance(names, (str, Path)):
        names = [names]
    files = []
    for name in names:
        if not isinstance(name, str) or name in ("", ".", "..") or any(c in name for c in ("/", "\\", ":")) or not name.isprintable():
            raise ValueError("Expected a workspace filename")
        path = root / name
        if path.is_symlink() or path.exists():
            raise ValueError("Expected a new file")
        files.append(path)
    return files


class ShellCommands:
    def command(self,command,check,timeout,expect_output,wait_for_url,**options):
        if not 0<timeout<=3600:
            raise ValueError("Use a positive timeout up to one hour")
        if self.running or not command.strip() or not command.isprintable() or scrub(command)!=command:
            raise ValueError("Use a free shell and a printable command without credentials")
        if wait_for_url:
            url=urlsplit(wait_for_url)
            if url.username is not None or url.query or url.fragment:
                raise ValueError("Use a public loopback URL without credentials or queries")
            if url.scheme!="http" or url.hostname not in ("127.0.0.1","localhost") or not url.port:
                raise ValueError("Expect a local HTTP server with a port")
        names = options.pop("expect_files", ())
        files = new_outputs(self.path.parent, names) if names else []
        if files and wait_for_url:
            raise ValueError("Expected a finite command")
        with self.scene("command",**options) as g:
            if files:
                self.check_source()
            self.prepare_command()
            self.cap.hold(self.snap(),.25)
            # Keep the prompt readable. Only capture the fresh transcript segment.
            log=self.transcript
            start=log.stat().st_size
            def output():
                return log.read_bytes()[start:].partition(b"\x1b]133;C\x07")[2]
            for ch,delay in zip(command,gestures.cadence(command,self.rec.plan.get("typing_speed",115),17)):
                self.send_key(ch)
                keysound.mark(self.cap,ch)
                time.sleep(.035)
                self.cap.hold(self.snap(),delay)
            wait_for(lambda: command.encode() in log.read_bytes()[start:],
                     "Command was not echoed by the shell",min(5,timeout))
            self.cap.hold(self.snap(),.25)
            keysound.mark(self.cap,"Enter")
            self.send_key("\r")
            g["event"]=self.cap.elapsed-self.cap.key_start
            if wait_for_url:
                wait_for(lambda:wait_for_url.encode() in output(),"Server URL not printed",timeout)
                with socket.create_connection((url.hostname,url.port),3):
                    self.running=True
                g["proof"]="server URL and listener verified"
                code=0
            else:
                end=wait_for(lambda:re.search(rb"\x1b\]133;D;(\d+)\x07",output()),"Command timed out",timeout)
                code=int(end[1])
                g["proof"]="shell completion verified"
            raw=output().split(b"\x1b]133;D;")[0].decode(errors="replace").replace("\r\n","\n").rstrip()
            if scrub(raw)!=raw:
                raise ValueError("Possible credential in terminal output")
            result=subprocess.CompletedProcess(command,code,stdout=raw)
            if check:
                result.check_returncode()
            if expect_output and expect_output not in raw:
                raise ValueError("Missing expected terminal output")
            if files:
                result.check_returncode()
                for path in files:
                    entry = self.page.locator(".explorer-viewlet").get_by_text(path.name, exact=True).first
                    wait_for(lambda: not path.is_symlink() and path.is_file() and entry.is_visible(),
                             "Generated file did not appear in Explorer", min(timeout, 8))
                self.check_source()
                self.verified_files.update(path.name for path in files)
                g["proof"] = "shell completion and new files in Explorer verified"
            time.sleep(.25)
            return result


class Editor(ShellCommands, Native):
    surface="editor"
    title="Visual Studio Code"

    def __init__(self,rec,page,path,text):
        super().__init__(rec)
        self.page,self.path,self.text=page,path,text
        self.factor=UI_SCALE
        self.running=False
        self.field=None
        self.verified_files=set()
        self.pointer_shape="arrow"

    def check_source(self):
        line = self.page.locator(".part.editor .monaco-editor .view-line").first.bounding_box(timeout=2000)
        panel = self.page.locator(".part.panel").first.bounding_box(timeout=2000)
        if not line or not panel or line["y"] + line["height"] > panel["y"]:
            raise ValueError("Keep the editor visible above the terminal")

    def panel_click(self, xy, shape, hover):
        page, cap = self.page, self.cap
        self.move(tuple(v*self.factor for v in xy), cursor=shape)
        def hold(duration):
            x,y=self.xy
            cap.cursor_overrides[len(cap.timeline)]=(round(x*cap.scale),round(y*cap.scale),shape)
            cap.hold(self.snap(), duration)
        hold(.14)
        page.wait_for_timeout(550 if shape=="hand" else 80)
        hold(hover)
        page.mouse.down()
        try:
            hold(.09)
        finally:
            page.mouse.up()
        page.wait_for_timeout(200)
        hold(.24)

    def terminal(self, **options):
        from playwright.sync_api import expect
        from .integrated import prompt, reveal
        if host() != "linux" or not Path("/usr/bin/script").is_file():
            raise RuntimeError("Integrated Bash requires Linux and util-linux script")
        if self.rec._pair:
            raise ValueError("Expand the editor before opening the panel")
        with self.scene("panel", **options) as g:
            screen = reveal(self.page, self.panel_click)
            expect(screen.locator(".xterm-rows")).to_contain_text("$", timeout=12000)
            wait_for(lambda: b"\x1b]133;D;" in self.transcript.read_bytes(), "Bash prompt", 5)
            self.panel_click(prompt(screen), "text", .15)
            self.field = screen.locator(".xterm-helper-textarea")
            expect(self.field).to_be_focused(timeout=3000)
            g["proof"]="Integrated terminal visible and focused"

    def prepare_command(self):
        from playwright.sync_api import expect
        expect(self.field).to_be_focused(timeout=1500)

    def send_key(self, key):
        self.prepare_command()
        if key == "\r":
            self.page.keyboard.press("Enter")
        else:
            self.page.keyboard.insert_text(key)

    def snap(self):
        if self.rec._pair:
            pair=self.rec._pair
            return pair.store(pair.final or pair.compose())
        from .desktop import workbench_frame
        i=self.cap.add(workbench_frame(self.page, 94))
        shape = getattr(self, "pointer_shape", None)
        x,y = self.xy
        self.cap.cursor_samples[i]=(round(x*self.cap.scale), round(y*self.cap.scale), shape) if shape else None
        return i

    def select(self,old,g):
        if not old or self.text.count(old)!=1:
            raise ValueError("Choose a unique, visible code fragment")
        target=self.page.locator(".monaco-editor .view-line").filter(has_text=old.splitlines()[0]).first
        target.wait_for(timeout=4000)
        region=bounds(target,dict(surface="editor",action="hover",highlight=old))
        self.move(tuple(v*self.factor for v in region["from"]))
        self.cap.hold(self.snap(),.18)
        self.page.mouse.down()
        try:
            self.move(tuple(v*self.factor for v in region["to"]),True)
        finally:
            self.page.mouse.up()
        self.page.wait_for_timeout(160)
        status=self.page.locator(".part.statusbar").inner_text()
        if not re.search(rf"Col\s+{region['column']}\s*\({region['count']} selected\)",status):
            raise RuntimeError("VS Code did not confirm the text selection")
        pane=target.evaluate("""el=>{const r=el.closest('.monaco-editor').getBoundingClientRect();
            return [r.left/innerWidth,r.top/innerHeight,r.right/innerWidth,r.bottom/innerHeight]}""")
        g.update(box=region["box"],context=region["context"],role="code",editor_bounds=pane,
                 event=self.cap.elapsed-self.cap.key_start,proof="verified editor selection")
        g["selection_at"]=g["event"]
        self.cap.hold(self.snap(),.32)

    def edit(self,old,new=None,*,append=False,**options):
        if new is not None and (not isinstance(new,str) or scrub(new)!=new):
            raise ValueError("Use plain text without credentials")
        with self.scene("code_selection",**options) as g:
            if old:
                self.select(old,g)
            elif append and self.text:
                # Collapse any prior selection without retyping the previous step.
                self.page.keyboard.press("Meta+ArrowDown" if host() == "macos" else "Control+End")
            elif self.text or not new:
                raise ValueError("An empty selection requires a blank starter file")
            else:
                target=self.page.locator(".monaco-editor .view-line").first
                box=target.bounding_box()
                self.move(((box["x"]+4)*self.factor,(box["y"]+box["height"]/2)*self.factor))
                self.page.mouse.click(*(v/self.factor for v in self.xy))
            if new is None:
                return
            if append:
                g["event"] = self.cap.elapsed - self.cap.key_start
            speed=self.rec.plan.get("typing_speed",110)
            for key,delay in zip(new or "\b",gestures.cadence(new or "\b",speed,len(self.cap.chapters))):
                keysound.mark(self.cap,key)
                if key in ("\n","\b"):
                    self.page.keyboard.press("Enter" if key=="\n" else "Backspace")
                else:
                    self.page.keyboard.insert_text(key)
                self.page.wait_for_timeout(20)
                self.cap.hold(self.snap(),delay)
            self.text=self.text.replace(old,new,1) if old else self.text + new
            g.pop("proof",None)

    def save(self,*,ready_selector=None,timeout=10000,**options):
        pair=self.rec._pair
        if ready_selector is not None and (not isinstance(ready_selector,str) or not ready_selector.strip()):
            raise ValueError("Use a non-empty selector")
        if not 0 < timeout <= 3600000:
            raise ValueError("Use a positive timeout up to one hour in milliseconds")
        if ready_selector and not pair:
            raise ValueError("A save result selector needs a paired browser")
        result=pair.page.locator(ready_selector) if ready_selector else None
        if result is not None and result.is_visible():
            raise ValueError("Choose a result that is not already visible before saving")
        with self.scene("save",**options) as g:
            shortcut = "Meta+s" if host() == "macos" else "Control+s"
            keysound.mark(self.cap,shortcut)
            self.page.keyboard.press(shortcut)
            wait_for(lambda:self.path.read_text()==self.text,"Saved file differed from typed code",5)
            if pair:
                pair.observe_save(result,timeout if result is not None else 1000)
            else:
                self.page.wait_for_timeout(200)
            proof = "saved source and browser change verified" if result is not None else "saved source verified"
            g.update(proof=proof,saved=True)


class Terminal(ShellCommands, Native):
    surface="terminal"
    title="Terminal"

    def __init__(self,rec,lesson):
        super().__init__(rec)
        self.lesson=lesson
        self.shell=lesson.shell
        self.transcript=self.shell.transcript
        self.mouse = (None if hasattr(self.shell, "mac_input") else
                      pointer(self.shell.display,self.shell.cookie,self.shell.stack))
        self.running=False

    def snap(self):
        i=self.lesson.snapshot(self.cap)
        self.cap.cursor_samples[i]=None
        return i

    def send_key(self, key):
        self.shell._send(key.encode())

    def prepare_command(self):
        if self.mouse:
            self.move((390,105))
            self.mouse.move(*self.lesson.pointer_position(390,105),.08)
            self.mouse.button(1)
            try:
                self.cap.hold(self.snap(),.09)
            finally:
                self.mouse.button(0)
