"""Synchronous scene capture on the existing layered video clock."""
from contextlib import contextmanager, ExitStack
from pathlib import Path
from dataclasses import replace
import json
import math
import re
import tempfile
import uuid
from time import monotonic
from .teaching import Teaching, labels
from .observation import outcomes, wait_stable
from playwright.sync_api import sync_playwright, Locator

from .api import Narration, Browser, Camera, Caption, Cursor, Audio, Project, export
from .capture import Capture
from .toolbar import Toolbar
from .record import POINTER, ready, run_step, cursor_speed, trajectory
from .pipeline import sprites
from .project import Project as Writer
from .browser_runtime import launch_checked
from .preferences import page_zoom
from . import keysound, pacing as timing
from .evidence import Guard, origin, sidecar
from .caption_content import plain
from .privacy import Privacy, scrub, clean


class Recorder:
    def __init__(self, project=None, *, page=None, resolution='4k', fps=60, browser=Browser(), environment=None,
                 theme=None, background=None, background_theme=None, terminal_transparency=0.0,
                 camera=Camera(), cursor=Cursor(), captions=Caption(), audio=Audio(), authenticity="strict",
                 narration=False, word_timing=False, teaching=None, humanization=None, pacing=None, pause_mode='auto', capture_speed='natural',
                 provenance=False, pace="natural", privacy=Privacy(), diagnostics=False, isolated=False, quality_check=None, layout="single", backend="auto",
                 workspace_name="project", **options):
        from .backends import resolve_backend
        from .layout import resolve_background
        if theme is not None:
            browser = replace(browser, theme=theme)
        if background is not None and background != "auto":
            options["background"] = background
        if background_theme is not None:
            options["background_theme"] = background_theme
        resolve_background(options.get("background", "aurora"), background_theme)
        self.backend = resolve_backend(backend)
        if (not isinstance(workspace_name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,49}", workspace_name)
                or scrub(workspace_name) != workspace_name):
            raise ValueError("Choose a short public workspace name without a path")
        self.workspace_name = workspace_name
        if not isinstance(privacy, Privacy):
            raise TypeError("Use Privacy(mode='mask' or 'blur', selectors=(... ,))")
        if teaching is not None and not isinstance(teaching,Teaching):
            raise TypeError("Use a Teaching instance")
        self.teaching=teaching
        self._reference=None
        if teaching:
            if teaching.grounding=="strict" and authenticity!="strict":
                raise ValueError("Strict teaching requires real capture")
            options.setdefault("typing_speed",teaching.behavior()["typing_speed"])
            if camera==Camera():
                options.setdefault("max_zoom",teaching.behavior()["max_zoom"])
        self._proof={}
        self._teaching_report=None
        if humanization is None:
            humanization="instructor" if teaching else "natural"
        self.privacy = privacy
        if isolated and page is not None:
            raise ValueError("Isolated capture requires a fresh browser")
        self.isolated = isolated
        if "exclude_apps" in options or "hide_notifications" in options:
            raise ValueError("System exclusions are unavailable. Use isolated=True for browser-only capture.")
        if quality_check is not None:
            if not isinstance(quality_check, bool):
                raise ValueError("quality_check must be a boolean")
            options["qa"] = quality_check
        self.quality_check = quality_check
        self.rehearsal = None
        self._quality = None
        self.diagnostics = diagnostics
        self._timings = []
        self._capture_s = self._export_s = 0
        if humanization not in ('precise','natural','instructor','energetic'):
            raise ValueError('Unknown humanization profile')
        if pause_mode not in ('auto','live','static') or capture_speed not in ('fast','natural'):
            raise ValueError('Invalid pause mode or capture speed')
        if pacing not in (None,'adaptive','original','compact','reading'):
            raise ValueError('Invalid export pacing')
        if pacing=='adaptive' or (humanization=='instructor' and pacing is None and pace=='natural'):
            pace='adaptive'
        self.export_defaults={key:options.pop(key) for key in ('workers','encoder','sync','breathing_room','auto_correct','max_retries')
                              if key in options}
        if pacing is not None or pace=='adaptive':
            self.export_defaults['pacing']=pacing or 'adaptive'
        if humanization=='instructor' or narration:
            self.export_defaults.setdefault('sync','settled')
        if isinstance(camera,str):
            camera=Camera(mode=camera)
        if 'max_zoom' in options:
            camera=Camera(camera.mode,options.pop('max_zoom'),camera.smooth)
        if 'cursor_speed' in options:
            cursor=replace(cursor,speed=options.pop('cursor_speed'))
        if any(not isinstance(sel, str) or not re.fullmatch(r"[.#][a-zA-Z_][a-zA-Z0-9_-]*", sel)
               for sel in cursor.hide_embedded):
            raise ValueError("Use simple #id or .class selectors for embedded cursors")
        if type(cursor.auto_replace) is not bool:
            raise ValueError("Use a boolean for Cursor.auto_replace")
        self._pointer_script = None
        if cursor.auto_replace or cursor.hide_embedded:
            guard = Path(__file__).with_name("pointer_guard.js").read_text(encoding="utf8")
            args = json.dumps(dict(auto=cursor.auto_replace, selectors=",".join(cursor.hide_embedded)))
            self._pointer_script = f"({guard})({args})"
        if pace not in ("natural", "brisk", "guided", "fixed", "adaptive"):
            raise ValueError("Unknown pacing")
        self.auto_labels = self.auto_voice = False
        self.guard = Guard(authenticity)
        self.provenance = provenance
        self._report = None
        self._expectations = {}
        self._exported = None
        if resolution not in ('4k','1080p') or fps not in (30,60):
            raise ValueError('Choose 4k or 1080p and 30 or 60 fps')
        if camera.mode not in ('smart','off','fixed','instructor') or not 1<=camera.max_zoom<=3:
            raise ValueError('Choose instructor, smart, fixed or off and max_zoom between 1 and 3')
        if browser.theme not in ('light','dark','system'):
            raise ValueError('Choose a light, dark or system theme')
        if cursor.movement not in ('natural','direct'):
            raise ValueError('Choose natural or direct movement')
        if isinstance(captions,bool):
            captions=Caption(enabled=captions)
        name=Path(project or f'recording-{uuid.uuid4().hex[:8]}').expanduser().resolve()
        self.project=Project(name if name.suffix=='.project' else Path(str(name)+'.project'))
        self.page=page
        self.external=page is not None
        self.fps=fps
        self.scale=2 if resolution=='4k' else 1
        self.camera=camera
        # Explicit recorder environment wins over the legacy browser setting.
        selected = browser.os if environment is None else environment
        self.environment = "macos" if selected == "mac" else selected
        if self.environment not in ("macos", "ubuntu"):
            raise ValueError("Choose environment='macos' or 'ubuntu'")
        os_name = "mac" if self.environment == "macos" else "ubuntu"
        if os_name == "ubuntu" and browser.name == "safari":
            raise ValueError("Safari requires the macOS environment")
        style=os_name if cursor.style=='auto' else ('mac' if cursor.style=='macos' else cursor.style)
        if style not in ('mac','ubuntu') or browser.name not in ('chrome','safari','none'):
            raise ValueError('Unknown cursor or browser')
        if type(terminal_transparency) not in (int, float) or not 0 <= terminal_transparency <= 1:
            raise ValueError("terminal_transparency must be a number from 0 to 1")
        self.terminal_transparency = terminal_transparency
        self.terminal_background = options.pop("terminal_background", None)
        if self.terminal_background is not None and not re.fullmatch(r"#[a-fA-F0-9]{6}", str(self.terminal_background)):
            raise ValueError("Use a #RRGGBB terminal_background")
        self.plan=dict(options,**captions.options(),cursor_style=style,cursor_speed=cursor_speed(cursor.speed),
                       os=os_name,browser_frame=browser.name,theme=browser.theme,zoom=page_zoom(browser.zoom),
                       keyboard_volume=keysound.volume(audio.keyboard_volume) if audio.keyboard else 0,
                       click_sounds=audio.clicks,pace=pace,optional_captions=True,
                       humanization=humanization,pause_mode=pause_mode,capture_speed=capture_speed)
        if cursor.movement=='direct':
            self.plan['motion']=dict(curve=0,overshoot=0,vary_clicks=False,approach=0)
        if layout not in ("single", "auto"):
            raise ValueError("Choose single or auto layout")
        self._layout_policy = layout
        self._pair = None
        self._desk=None
        self._active_window="main"
        self.desktop=None
        self.script={}
        self.voice=Narration() if narration is True else narration
        if self.voice is not False and (not isinstance(self.voice,Narration) or self.voice.script):
            raise ValueError('Use an inline Narration for capture planning')
        if word_timing and (not self.voice or self.voice.provider!='kokoro' or not self.voice.volume):
            raise ValueError('Word timing requires audible local Kokoro narration during capture')
        self.word_timing=word_timing
        self.lines={}
        self.line_cache={}
        self.active=False
        self.inside=False

    def __enter__(self):
        self._start = monotonic()
        root=self.project.root
        if root.exists():
            raise FileExistsError(f'Choose a new project or use Project.load({str(root)!r})')
        root.parent.mkdir(parents=True,exist_ok=True)
        with ExitStack() as stack:
            tmp=stack.enter_context(tempfile.TemporaryDirectory())
            c=self.cap=Capture(tmp,self.scale,self.fps)
            stack.callback(c.close)
            c.cursor_samples={}
            c.cursor_overrides={}
            c.toolbar=Toolbar(c,self.plan)
            if self.external:
                b=self.page.context.browser
                if not b or not self.page.viewport_size:
                    raise ValueError('Use a Playwright page with a browser and a fixed viewport')
            else:
                pw=self._pw=stack.enter_context(sync_playwright())
                b,self.browser_info=launch_checked(pw)
                stack.callback(b.close)
                settings = dict(service_workers="block", accept_downloads=False, permissions=[]) if self.isolated else {}
                self.page=b.new_page(**settings,viewport=c.viewport,color_scheme=None if c.toolbar.theme=='system' else c.toolbar.theme)
            p=self.page
            self._install_pointer_guard(p, stack)
            init = p.add_init_script(script=self.privacy._script())
            if init is not None:
                stack.callback(init.close)
            self.guard.attach(p)
            stack.callback(self.guard.detach)
            original=p.viewport_size
            if self.external:
                stack.callback(self._restore,original,{k:v for k,v in vars(p).items() if k in self._attrs})
                for frame in p.frames:
                    frame.evaluate(self.privacy._script())
                if original!=c.viewport:
                    p.set_viewport_size(c.viewport)
            c.toolbar.setup(b)
            if c.toolbar.top:
                stack.callback(c.toolbar.tab.close)
            style=self.plan['cursor_style']
            atlas=sprites(b,POINTER,self.scale,style)
            self.writer=Writer(root,c,self.plan,True)
            self.writer.atlas(style,atlas)
            p._recorder_restore=self.external
            p._accelerated=False
            p._layered=True
            p._scale=self.scale
            self._windows={"main":(p,self.guard)}
            self._active_window="main"
            self.stack=stack.pop_all()
            self.active=True
        return self

    _attrs=('_recorder_restore','_scale','_accelerated','_layered','_zoom','_tour_xy')

    def _restore(self,viewport,attrs):
        p=self.page
        for k in self._attrs:
            vars(p).pop(k,None)
        vars(p).update(attrs)
        if not p.is_closed():
            for frame in p.frames:
                if not frame.is_detached():
                    frame.evaluate("window.__sfPrivacy?.dispose(); window.__sfPointerGuard?.dispose()")
            p.evaluate("""()=>{window.__tourCursor?.dispose?.();
              delete window.__sfPageFit;
              const z=window.__recorderZoom;
              if(z){document.documentElement.style.setProperty('zoom',...z);delete window.__recorderZoom}}""")
            if p.viewport_size!=viewport:
                p.set_viewport_size(viewport)

    def _install_pointer_guard(self, page, stack):
        if self._pointer_script:
            handle = page.add_init_script(script=self._pointer_script)
            if handle is not None:
                stack.callback(handle.close)
            for frame in page.frames:
                if not frame.is_detached():
                    frame.evaluate(self._pointer_script)

    def _ready(self, *, animate_fit=False):
        self.page.evaluate(self.privacy._script())
        plan=self.plan
        if animate_fit and getattr(self.page,"_zoom",None) and self.page.evaluate("window.__sfPageFit"):
            # Keep the current size until run_step records the eased move to the cached fit.
            plan=dict(plan,zoom=self.page._zoom)
        ready(self.page,plan)

    def _plan_line(self, text, target=None, cue=None):
        if not self.voice or not text or not self.voice.volume:
            return None
        from .voice_plan import prepare
        if not isinstance(text,str):
            raise ValueError('Narration-first capture requires inline text')
        key=(text,target,cue)
        if not self.voice.cache or key not in self.line_cache:
            line=prepare(self.voice,text,target,cue,word_timing=self.word_timing)
            if self.voice.cache:
                self.line_cache[key]=line
        else:
            line=self.line_cache[key]
        self.lines[len(self.writer.shots)+1]=line
        return line

    def _save(self,action,caption,narration,geometry,stages=None):
        w=self.writer
        w.actions.append(action)
        w.captions.append(clean(caption))
        mode=self.camera.mode
        shot=dict(geometry=geometry,instructor=mode=='instructor',camera={'instructor':'smart','smart':'smart','fixed':self.camera.max_zoom,'off':1}[mode],
                  max_zoom=self.camera.max_zoom,smooth=self.camera.smooth)
        if self.plan['click_sounds'] and action=='click':
            shot['click_sound']=geometry['event']
        if self.cap.keystrokes:
            shot['keystrokes']=sorted(self.cap.keystrokes)
        if stages:
            shot["stage"]=stages
        if self.teaching and self.teaching.grounding=="strict":
            self.teaching._check_sources([self._reference] if self._reference else [])
            shot["sources"]=[self._reference["url"]]
            self.writer.info.setdefault("teaching_refs",{})[str(len(w.shots)+1)]=[self._reference]
        if self._active_window!="main" or len(self._windows)>1:
            shot.update(self._window_metadata(self._active_window))
        w.shots.append(shot)
        if narration:
            narration = clean(narration)
            self.script[str(len(w.shots))]=dict(text=narration) if isinstance(narration,str) else narration

    def _finish(self):
        if self.active:
            if self.inside or not self.writer.shots:
                raise ValueError('Finish at least one complete scene before exporting')
            self.cap.close()
            if any(g.failed for _,g in self._windows.values()):
                self.guard.reject("Cannot finish a failed capture")
            self.guard.require_result()
            self.writer.info["evidence"] = dict(
                self.guard.report("mixed" if self._desk else "playwright"), presentation=dict(
                    frame=self.plan["browser_frame"], camera=self.camera.mode, redaction=self.privacy.mode,
                    cursor=self.plan["cursor_style"], captions=self.plan["captions"],
                    keyboard_volume=self.plan["keyboard_volume"]))
            if self.teaching:
                from dataclasses import asdict
                self.writer.info["teaching"]=asdict(self.teaching)
                self.writer.info["teaching_evidence"]=self._proof
            self.writer.finish()
            if self.teaching:
                from .direction import direct
                direct(self.writer.timeline,self.teaching,self._proof)
                if self.voice and self.voice.volume:
                    from .voice_plan import prepare
                    for edit in self.writer.timeline:
                        if edit.get("reuse"):
                            self.lines[edit["voice_id"]]=prepare(self.voice,edit["caption"],word_timing=self.word_timing)
                (self.project.root/"timeline.json").write_text(json.dumps(self.writer.timeline,indent=2))
            self._report = self.writer.info["evidence"]
            (self.project.root/'narration.json').write_text(json.dumps(self.script,indent=2))
            self.active=False

    def __exit__(self,kind,error,tb):
        try:
            if self.desktop:
                self.desktop.close(kind, error, tb)
                if kind is None:
                    self._report = dict(self.guard.report("desktop"),
                                        presentation=dict(environment=self.environment))
            elif kind is None:
                self._finish()
        finally:
            self.active=False
            self.stack.close()
            self._capture_s = monotonic() - self._start

    def wait_until_stable(self, *, timeout=2500, quiet=200, region=None):
        """Wait off camera for a quiet viewport or (x, y, width, height) in CSS pixels."""
        self._check()
        if self.desktop or self._native():
            raise ValueError("Visual settling requires a browser page")
        result = wait_stable(self.page, timeout, quiet, region)
        if not result["stable"]:
            self.guard.reject("The browser did not settle before the deadline")
        return result

    def verify(self):
        """Summarize capture checks in capture order, without reading page content."""
        if self.guard.failed:
            evidence = self.guard.report()
            rows = outcomes(evidence)

        else:
            evidence = self.validate()
            rows = outcomes(evidence)
        return dict(status="failed" if self.guard.failed else "complete",
                    scenes=rows, verified=sum(x["status"]=="verified" for x in rows),
                    warnings=evidence["warnings"], qa_flags=evidence.get("qa_flags"),
                    capture_s=round(self._capture_s, 4), export_s=round(self._export_s, 4),
                    timings=list(self._timings))

    def report(self):
        """Combine capture observations and last-export checks without page text."""
        result = self.verify()
        timings = result["timings"]
        result.update(
            rehearsal=self.rehearsal,
            privacy=dict(mode=self.privacy.mode if not self.desktop else None,
                         peak_marked_elements=max((t["marked"] for t in timings if "marked" in t), default=None),
                         scope="main document at scene end" if not self.desktop else "not inspected"),
            visual=self._quality,
            framing=[dict(scene=t["scene"], zoom=t["zoom"], clipped=t["clipped"])
                     for t in timings if "zoom" in t],
        )
        if self._exported:
            stats=self._exported[3]
            result['scene_timing']=stats.get('scene_timing',[])
            result['cache_hits']=stats.get('cache_hits',0)
        result["needs_review"] = bool(result["warnings"] or result["status"] == "failed" or
            self._quality is None or result["qa_flags"] or
            any(row["status"] == "inconclusive" for row in result["scenes"]))
        if self.teaching:
            result["teaching"]=self._teaching_report
            result["needs_review"] |= not self._teaching_report or self._teaching_report["needs_review"]
        return result

    def validate(self):
        """Return capture observations and warnings after successful completion."""
        if self._report is None or self.guard.failed:
            raise RuntimeError("No completed capture to validate")
        return json.loads(json.dumps(self._report))

    def review(self, *, expected=None, ocr=True):
        """Inspect the last exported MP4. Expected text uses 1-based output scenes."""
        from .visual_review import review
        if not self._exported:
            raise RuntimeError("Export an MP4 before calling review()")
        return review(*self._exported, self.validate(), self._expectations, expected, ocr)

    def _remember(self, output, stats):
        self._quality = self._exported = None
        path = Path(output).resolve()
        if path.suffix.lower() == ".mp4":
            stat = path.stat()
            snapshot = dict(stats)
            if "qa_flags" in stats:
                qa = json.loads(path.with_suffix(".qa.json").read_text())
                self._quality = dict(frames_checked=qa["frames_checked"], flags=qa["flags"],
                                     scenes=qa["scenes"])
                snapshot["review_issues"] = {row["scene"]: row["issues"] for row in qa["scenes"]}
            self._exported = (path, stat.st_size, stat.st_mtime_ns, snapshot)

    def export(self, output, *, provenance=None, **options):
        started = monotonic()
        report = Path(output).with_suffix(".diagnostics.json")
        if self.diagnostics and report.exists() and not options.get("preflight"):
            raise FileExistsError(report)
        enabled = self.provenance if provenance is None else provenance
        if self.desktop:
            self.validate()
            result = self.desktop.export(output, **options)
            self._remember(output, {})
            if enabled:
                sidecar(output, self.validate())
            self._diagnose(report, started)
            return result
        self._finish()
        self.validate()
        if self.quality_check is not None:
            options.setdefault("qa", self.quality_check)
        for key,value in self.export_defaults.items():
            options.setdefault(key,value)
        if self.voice:
            options.setdefault('narration',self.voice)
            if options['narration'] is True:
                options['narration']=Narration()
            if (options['narration']==self.voice and not options.get('voice_script')
                    and json.loads((self.project.root/'narration.json').read_text())==self.script):
                options['_planned']=self.lines
        metadata = {}
        result = export(self.project, output, provenance=enabled, _review=metadata, **options)
        if options.get("preflight"):
            return result
        self._teaching_report=result.get("teaching")
        self._remember(output, {**result, **metadata})
        self._report.pop("qa_flags", None)
        if "qa_flags" in result:
            self._report["qa_flags"] = result["qa_flags"]
        self._diagnose(report, started)
        return result

    def _diagnose(self, path, started):
        self._export_s = monotonic() - started
        if self.diagnostics:
            with path.open("x", encoding="utf-8") as f:
                json.dump(self.report(), f, indent=2)

    def _check(self):
        if not self.active or self.inside:
            raise RuntimeError('Use an active Recorder outside nested scenes')

    def _native(self):
        return self._desk.windows.get(self._active_window) if self._desk else None

    def _open_native(self,name,kind,args,scene):
        self._check()
        if self._pair:
            raise ValueError("Expand a paired window first")
        if self.desktop or self.external or self.isolated:
            raise ValueError("Use a managed, non-isolated browser for native windows")
        self._check_name(name)
        if name in self._windows:
            raise ValueError("Choose another name or use switch_window")
        self.guard.require_result()
        if not self._desk:
            from .native_windows import Workspace
            self._desk=Workspace(self)
        getattr(self._desk,kind)(name,*args)
        self._windows[name]=(None,self.guard)
        self._identify_main()
        return self.switch_window(name,**scene)

    def open_editor(self, path, *, window=None, assets=(), **scene):
        """Copy the script and explicitly selected sibling inputs into a scratch editor."""
        if self.backend == "browser":
            raise ValueError("Browser-only backend cannot open an editor")
        if window is None and self.backend in ("screencapturekit", "windows"):
            window = "code"
        if window is not None:
            return self._open_native(window,"editor",(path, assets) if assets else (path,),scene)
        if assets:
            raise ValueError("Provide a named editor window for assets")
        if scene:
            raise ValueError("Supply a window name for mixed capture")
        if self.teaching:
            raise ValueError("Teaching review supports browser scenes only")
        if self.isolated:
            raise ValueError("Isolated capture only records the browser page")
        self._check()
        if self.external or self.desktop or self.writer.shots:
            raise RuntimeError("Open the editor first in a new Recorder")
        from .studio import Studio
        self.desktop = Studio(self._pw, self.project.root, self.fps, self.environment)
        self.desktop.editor(path)

    def save_output(self, name, destination):
        """Save a verified Explorer result before the scratch workspace closes."""
        import shutil
        self._check()
        editor = self._native()
        if not editor or name not in getattr(editor, "verified_files", set()):
            raise ValueError("Verify the generated file with run(expect_files=...) first")
        source = editor.path.parent / name
        if source.is_symlink() or not source.is_file():
            raise ValueError("The generated file is no longer available")
        target = Path(destination)
        with source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        return target

    def _studio(self):
        self._check()
        if not self.desktop:
            raise RuntimeError("Call open_editor first")
        return self.desktop

    def open_terminal(self, *, shell=None, window=None, env=None, **scene):
        editor = self._native()
        if window is None and self.backend == "x11" and editor and editor.surface == "editor":
            if shell not in (None, "bash") or env:
                raise ValueError("Integrated Bash uses the editor environment")
            return editor.terminal(**scene)
        if self.backend in ("browser", "windows"):
            raise ValueError("Standalone terminal capture requires macOS or Linux. Run showflow capabilities.")
        if self.backend == "screencapturekit":
            if shell not in (None, "zsh") or self.environment != "macos":
                raise ValueError("Apple Terminal requires zsh and environment='macos'")
            shell = "zsh"
            if window is None and self._desk:
                window = "terminal"
        if window is not None:
            return self._open_native(window,"terminal",(env,shell or "bash"),scene)
        if env or scene:
            raise ValueError("Supply a window name for mixed capture")
        if self.teaching:
            raise ValueError("Teaching review supports browser scenes only")
        if self.isolated:
            raise ValueError("Isolated capture only records the browser page")
        self._check()
        if self.desktop:
            if shell not in (None, "bash"):
                raise ValueError("The integrated terminal uses Bash")
            return self.desktop.terminal()
        if self.external or self.writer.shots:
            raise RuntimeError("Open a standalone terminal before browser actions")
        from .studio import Studio
        self.desktop = Studio(self._pw, self.project.root, self.fps, self.environment)
        self.desktop.terminal_transparency = self.terminal_transparency
        self.desktop.terminal_background = self.terminal_background
        if self.plan.get("background") is not None or self.plan.get("background_image"):
            self.desktop.backdrop = self.cap.layout.background
        default_shell = "zsh" if self.environment == "macos" else "bash"
        self.desktop.standalone(default_shell if shell is None else shell)

    def run(self, command, *, check=True, timeout=30, expect_output=None, wait_for_url=None, expect_files=(), **scene):
        unknown = scene.keys() - {"caption", "narration", "stage", "hold", "sync", "cue"}
        if unknown:
            raise TypeError(f"Unexpected run argument {sorted(unknown)[0]!r}")
        if expect_files:
            if not self._native() or self._native().surface != "editor" or wait_for_url:
                raise ValueError("Use expect_files with a finite integrated terminal command")
            scene["expect_files"] = expect_files
        if self._native():
            if self._native().surface!="terminal" and getattr(self._native(),"field",None) is None:
                raise ValueError("Switch to the terminal first")
            if wait_for_url is None and re.fullmatch(
                    r"(?:python3? -m )?streamlit run [\w./-]+\.py", command.strip()):
                wait_for_url = "http://127.0.0.1:8501"
            return self._native().command(command,check,timeout,expect_output,wait_for_url,**scene)
        if wait_for_url or scene:
            raise ValueError("Use a named terminal")
        studio = self._studio()
        if scrub(command) != command:
            raise ValueError("Possible credential in terminal command. Use a safe command.")
        if hasattr(studio, "field") or hasattr(studio, "window"):
            result = studio.command(command, check=check, timeout=timeout)
            if expect_output is not None and (not expect_output or expect_output not in result.stdout):
                self.guard.reject("Expected output missing from terminal transcript")
            self.guard.events.append(dict(action="command", exit_code=result.returncode,
                                          output_checked=expect_output is not None))
            return result
        if expect_output is not None:
            raise ValueError("Open a terminal before checking command output")
        result = studio.run(command)
        self.guard.events.append(dict(action="server", outcome="health check"))
        return result

    @property
    def is_paired(self):
        """Whether a named editor and live page currently share the frame."""
        return self._pair is not None

    def layout(self, mode, *, windows=None, window=None, ratio=.5):
        """Arrange an active named editor with a running page or expand either one."""
        if self.desktop and windows is None and window is None:
            return self._studio().layout(mode)
        self._check()
        if mode == "single" and self._pair and windows is None:
            return self._pair.leave(window or self._active_window)
        if mode not in ("side-by-side", "auto") or self._pair or window is not None:
            raise ValueError("Choose a pair or expand a currently paired window")
        from .paired import Pair
        return Pair(self, windows, ratio).enter(mode=="auto")

    def append_code(self, text, *, narration=None, sync="action", **scene):
        """Type one narrated step at the end of the current named VS Code file."""
        editor = self._native()
        if not editor or editor.surface != "editor":
            raise ValueError("Open a named editor before appending code")
        if not isinstance(text, str) or not text:
            raise ValueError("Provide a non-empty code step")
        return editor.edit("", text, append=True, narration=narration, sync=sync, **scene)

    def replace(self, old, new, **scene):
        if self._native():
            if self._native().surface!="editor":
                raise ValueError("Switch to the editor first")
            return self._native().edit(old,new,**scene)
        self._studio().replace(old, new)

    def save(self, **scene):
        if self._native():
            if self._native().surface!="editor":
                raise ValueError("Switch to the editor first")
            return self._native().save(**scene)
        self._studio().save()

    def _window_metadata(self,name):
        titles={"app":"Streamlit","colab":"Google Colab","jupyter":"Jupyter",
                "notebook":"Notebook","main":"Browser"}
        return dict(window_id=list(self._windows).index(name),surface="browser",
                    window_title=titles.get(name.lower(),name),app_transition="mission-control")

    def _identify_main(self):
        for shot in self.writer.shots:
            if "window_id" not in shot:
                shot.update(self._window_metadata("main"))

    @staticmethod
    def _check_name(name):
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]{0,39}",name) or scrub(name)!=name:
            raise ValueError("Use a short public window label without URLs or credentials")

    def _activate_window(self,name,*,create):
        self._check()
        if self.desktop or self.external:
            raise ValueError("Named windows require a Recorder-managed browser")
        if self._pair:
            raise ValueError("Expand a paired window with layout('single') first")
        self._check_name(name)
        self.guard.require_result()
        if name not in self._windows:
            if not create:
                raise ValueError("Open this window before switching to it")
            settings=dict(service_workers="block",accept_downloads=False,permissions=[]) if self.isolated else {}
            theme=self.cap.toolbar.theme
            page=self._windows["main"][0].context.browser.new_page(viewport=self.cap.viewport,
                color_scheme=None if theme=="system" else theme,**settings)
            self.stack.callback(page.close)
            self._install_pointer_guard(page, self.stack)
            init=page.add_init_script(script=self.privacy._script())
            if init is not None:
                self.stack.callback(init.close)
            page._recorder_restore=False
            page._accelerated=False
            page._layered=True
            page._scale=self.scale
            guard=Guard(self.guard.mode)
            guard.events=self.guard.events
            guard.attach(page)
            self.stack.callback(guard.detach)
            self._windows[name]=(page,guard)
            # Earlier, unnamed scenes belong to the original browser window.
            self._identify_main()
        page,guard=self._windows[name]
        if page is None and create:
            raise ValueError("That name belongs to a native window")
        if page is not None and page.is_closed():
            self.guard.reject("Destination window has closed")
        if name!=self._active_window:
            if page is not None:
                page.bring_to_front()
            self.page,self.guard,self._active_window=page,guard,name
            if hasattr(self,"_planner_tools"):
                self._planner_tools.page=page
                self._planner_tools.refs.clear()

    def switch_window(self,window,**scene):
        """Return to a live named browser window and capture its current state."""
        previous = self._active_window
        was_browser = not self._native() and self.page is not None and self.page.url != "about:blank"
        self._activate_window(window,create=False)
        if self._native():
            result = self._native().overview(**scene)
            if (self._layout_policy=="auto" and was_browser and self._native().surface=="editor"
                    and "refinement" in self.writer.shots[-1].get("stage", [])):
                self.layout("auto", windows=[window, previous])
            return result
        return self._overview(scene)

    def open(self,url,*,window=None,**scene):
        if window is None and self.backend in ("screencapturekit", "windows") and self._native():
            window = "app"
        if self.desktop:
            if window is not None:
                raise ValueError("Named windows require a Recorder-managed browser")
            return self._studio().open(url, **scene)
        self._check()
        self.guard.require_result()
        if self.guard.enabled:
            origin(url)
        if window is not None:
            self._activate_window(window,create=True)
        if self._native():
            raise ValueError("Supply a browser window name")
        self.page.goto(url,wait_until='domcontentloaded')
        return self._overview(scene)

    def _overview(self,scene):
        self.page.locator('body').wait_for(state='attached')
        ready_target=self.page.locator(scene.pop("ready_selector")) if "ready_selector" in scene else None
        if ready_target is not None:
            ready_target.wait_for(state="visible")
        # Full-screen web apps can position every visible child outside a zero-height body.
        target=self.page.locator("body")
        if not target.is_visible():
            target=ready_target if ready_target is not None else self.page.locator("html")
        self.guard.inspect(self.page)
        if self.plan["pace"] != "adaptive":
            scene.setdefault("hold", 1.6)
        return self._act('show',target,overview=True,park_after=False,**scene)

    def _act(self,action,target,*,caption='',narration=None,**options):
        self._check()
        stages=labels(self.teaching,options.pop('stage',None))
        if self._native():
            raise ValueError("Switch to a browser window before using browser actions")
        if self.teaching and self.teaching.grounding=="strict" and not self._reference:
            raise ValueError("Check official documentation with reference() before this action")
        plain(caption)
        p=self.page
        if isinstance(target,Locator) and target.page is not p:
            raise ValueError("Switch to the target window before using its locator")
        self.guard.require_result()
        self.guard.inspect(p)
        self._ready(animate_fit=options.get('zoom')=='auto')
        if isinstance(target,str):
            target=p.locator(target) if target=='body' or target.startswith(('css=','#','[','.','xpath=')) else p.get_by_text(target,exact=True)
            if target.count() > 1:
                raise ValueError("Multiple matches. Pass a unique Playwright locator, such as rec.page.get_by_role('link', name='API reference', exact=True).")
        if action in ('fill','type') and not isinstance(target,Locator):
            from .record import locate
            target=locate(p,target)
        if action in ('fill','type') and target.evaluate("el=>el.type==='password'"):
            raise ValueError('Do not record password fields')
        if action == "type" and "result" not in options and self.guard.enabled:
            # Predict only ordinary text controls with a known selection.
            expected = target.evaluate("""(e, text) => {
              if (typeof e.selectionStart !== 'number') return null;
              return e.value.slice(0, e.selectionStart) + text + e.value.slice(e.selectionEnd);
            }""", options["value"])
            if expected is not None:
                options["result"] = expected
        if self.auto_labels:
            if not caption and action in ("show", "click", "scroll"):
                from .record import locate
                label = p.title() if options.get("overview") else locate(p, target).inner_text(timeout=3000)
                if not options.get("overview") and locate(p, target).evaluate(
                    "e=>!!(e.closest('[data-showflow-private]') || e.querySelector('[data-showflow-private]'))"
                ):
                    label = "[redacted]"
                caption = scrub(" ".join(label.split()))[:90]
            if self.auto_voice and narration is None:
                narration = plain(caption)
        caption = clean(caption)
        if options.get('hold')=='auto':
            options.pop('hold')
            options['auto_timing']=True
        elif 'hold' in options:
            timing.duration(options['hold'])
        mode=options.get('pause_mode',self.plan['pause_mode'])
        if mode not in ('auto','live','static'):
            raise ValueError('Invalid pause mode')
        if options.get('sync') not in (None,'settled','action','scene','auto'):
            raise ValueError('Invalid scene sync')
        step=dict(options,action=action,target=target,caption=caption)
        if self.teaching and "hold" not in options:
            step["teaching_budget"]=self.teaching._budget(stages,caption if self.cap.captions else "")
        cue=step.pop('cue',None)
        if cue is not None and (not self.voice or not narration or action!='select' or
                                not isinstance(cue,str) or not cue.strip()):
            raise ValueError('Use a spoken cue with narration-first highlight')
        line=self._plan_line(narration,step.get('selected_text'),cue)
        if line:
            step['audio_s']=line.duration
            step['cue_s']=line.cue
            step['tail_s']=max(.35,self.export_defaults.get('breathing_room',.28),
                               self.plan.get('caption_fade') or 0)
            step['sync']=step.get('sync') or self.export_defaults.get('sync','settled')
        elif isinstance(narration,str) and narration and 'hold' not in options:
            step['speech_budget']=min(60,len(narration.split())/2.3+.7)
        before = p.url
        try:
            stat=run_step(p,self.plan,step,self.cap,guard=self.guard)
            if action == "click" and self.guard.enabled:
                before = self.guard.click_url
            evidence = next((k for k in ("expect", "path") if k in step), None)
            if action == "type" and "result" in step:
                evidence = "value"
            if options.get("overview"):
                stat["geometry"]["overview"] = True
            if action == "fill":
                evidence = "value"
            if action == "click" and not evidence:
                if before != p.url:
                    evidence = "URL changed"
                elif (not self.guard.enabled or not self.guard.was_focused) and isinstance(target, Locator) and target.count() == 1 and target.evaluate("e => e === document.activeElement && e.matches('input,textarea,[contenteditable=true]')"):
                    evidence = "field focused"
            if stat["geometry"].get("scroll_verified"):
                evidence = "panel moved"
            self.guard.observe(p, action, evidence)
            self._timings.append(dict(scene=len(self.guard.events),
                                      **{k: round(stat[k], 4) for k in
                                         ("locate_s", "action_s", "verify_s", "video_start", "video_end")},
                                      zoom=stat["zoom"], clipped=stat["geometry"].get("clipped", False),
                                      marked=p.locator("[data-showflow-private]").count(),
                                      hold=stat["timing"]["hold"], reason=stat["timing"]["reason"],
                                      observation=stat["geometry"].get("observation")))
        except Exception:
            self.guard.failed = True
            raise
        self._save(action,caption,narration,stat['geometry'],stages)
        self.writer.shots[-1]['explicit_hold']='hold' in options
        if options.get('sync'):
            self.writer.shots[-1]['sync']=options['sync']
        return stat

    def expect_text(self, text, *, timeout=5000):
        """Require visible text in the viewport, without saving the text."""
        from time import monotonic
        self._check()
        try:
            if not text.strip() or not self.guard.events or self.desktop or (self._native() and not self._pair):
                raise ValueError("Supply visible text after a browser action")
            page = self._pair.page if self._pair else self.page
            guard = self._pair.guard if self._pair else self.guard
            match = page.get_by_text(text, exact=True).filter(visible=True)
            deadline = monotonic() + timeout / 1000
            while not match.evaluate_all("""nodes => nodes.some(node => {
                const r = node.getBoundingClientRect();
                return r.width && r.height && r.right > 0 && r.bottom > 0 &&
                    r.left < innerWidth && r.top < innerHeight;
            })"""):
                if monotonic() >= deadline:
                    self.guard.reject("Expected text did not appear in the viewport")
                page.wait_for_timeout(50)
            guard.inspect(page)
            guard.check_text_change(text)
            self.guard.events[-1]["outcome"] = "text in viewport"
            self._expectations.setdefault(len(self.guard.events), []).append(text)
            if self.teaching:
                # The text may have appeared after the prior scene's last image.
                stages=self.writer.shots[-1].get("stage",[])
                if "result" in stages and not self._pair:
                    self.pause(self.teaching._budget(stages,"")[1])
                self._proof[str(len(self.writer.shots))]="text in viewport"
        except Exception:
            self.guard.failed = True
            raise

    def scroll_to(self, target, **kw):
        return self.scroll(target=target, **kw)

    def click(self,target,**kw):
        return self._act('click',target,**kw)

    def hover(self,target,**kw):
        if self.desktop:
            return self._studio().hover(target, **kw)
        return self._act('hover',target,**kw)

    def show(self,target,**kw):
        return self._act('show',target,**kw)

    def fill(self,target,value,**kw):
        return self._act('fill',target,value=value,**kw)

    def type(self,target,value,**kw):
        return self._act('type',target,value=value,**kw)

    def press(self,target,key,**kw):
        return self._act('press',target,key=key,**kw)

    def scroll(self,direction='down',amount=500,*,target=None,**kw):
        if direction not in ('down','up') or not math.isfinite(amount) or amount<=0:
            raise ValueError('Scroll up or down by a positive amount')
        if target is not None:
            return self._act('scroll',target,**kw)
        return self._act('scroll','body',delta=amount*self.scale*(1 if direction=='down' else -1),
                         park_after=False,**kw)

    def pause(self, seconds, *, mode=None):
        """Extend the current scene without another action or a camera cut."""
        self._check()
        timing.duration(seconds)
        if self.desktop or not self.writer.shots:
            raise ValueError('Pause after a recorded action')
        if self._native():
            if mode not in (None,"auto","static"):
                raise ValueError("Named native windows support static pauses")
            start,_,caption=self.cap.chapters[-1]
            self.cap.hold(self._native().snap(),seconds)
            self.cap.chapters[-1]=(start,self.cap.elapsed,caption)
            self.writer.shots[-1]["explicit_hold"]=True
            return
        self.guard.require_result()
        self.guard.inspect(self.page)
        cap=self.cap
        shot=self.writer.shots[-1]
        geometry=shot['geometry']
        def snapshot():
            frame=cap.add(self.page.screenshot(type='jpeg', quality=94, caret='initial'))
            cap.cursor_samples[frame]=self.page.evaluate("""()=>{
                const c=window.__tourCursor;
                return c&&!c.hidden?[c.x,c.y,c.kind]:null
            }""")
            return frame
        start,_,caption=cap.chapters[-1]
        timing.reading_pause(self.page,cap,snapshot(),seconds,snapshot,geometry,
                             self.plan['pause_mode'] if mode is None else mode)
        cap.chapters[-1]=(start,cap.elapsed,caption)
        geometry['auto_hold']=0
        shot['explicit_hold']=True
        self.guard.inspect(self.page)
        if self._timings and self._timings[-1]['scene']==len(self.writer.shots):
            self._timings[-1].update(video_end=cap.elapsed, reason='explicit pause',
                                        hold=self._timings[-1]['hold']+seconds)

    def teaching_hint(self, *, failure=False):
        """Suggest the next move from actual captured stages and verification."""
        self._check()
        if not self.teaching:
            raise ValueError("Pass teaching=Teaching()")
        completed=[]
        verified=False
        for i,shot in enumerate(self.writer.shots,1):
            stages=shot.get("stage",[])
            completed.extend(stages)
            if "result" in stages and str(i) in self._proof:
                verified=True
        return self.teaching.next_step(completed,failure=failure,verified=verified)

    def reference(self,url,query,component="Documentation"):
        """Check an official source outside the recording for subsequent actions."""
        from .sources import lookup
        self._check()
        self._reference=None
        ref=lookup(self._windows["main"][0],url,query,component)
        if self.teaching:
            self.teaching._check_sources([ref])
        self._reference=dict(ref)
        return ref

    def choreograph(self,narration,cues,*,target=None,stage=None):
        """Select visible strings in order during a single local utterance."""
        from .voice_plan import prepare, sequence
        if not self.word_timing:
            raise ValueError("Use narration=True and word_timing=True")
        pairs=list(cues)
        if len(pairs)<2 or any(len(p)!=2 for p in pairs):
            raise ValueError("Supply at least two (spoken word, visible text) pairs")
        line=prepare(self.voice,narration,word_timing=True)
        first=len(self.writer.shots)+1
        try:
            options={} if self._native() else dict(lead=.1,park_after=False)
            actions=[self.highlight(text,target=target,stage=stage,hold=.2,**options,
                                    caption=text if self.cap.captions else "")
                     for _,text in pairs]
            parts=sequence(line,[word for word,_ in pairs],
                           [a["geometry"]["selection_at"] for a in actions],self.fps)
            self.lines.update(enumerate(parts,first))
            return actions
        except Exception:
            self.guard.failed=True
            raise

    def explain(self, phrases, *, target=None, stage=None):
        """Select each visible phrase once and synchronize its explanation at export."""
        pairs=list(phrases)
        if not pairs or any(not isinstance(pair,(list,tuple)) or len(pair) not in (2,3) or
                            not all(isinstance(s,str) and s.strip() for s in pair) for pair in pairs):
            raise ValueError('Provide (visible text, narration[, spoken cue])')
        return [self.highlight(text,target=target,narration=line,sync='settled',hold='auto',
                               caption=text if self.plan['captions'] else '',
                               cue=extra[0] if extra else None,stage=stage)
                for text,line,*extra in pairs]

    def highlight(self,text,*,target=None,focus=False,**kw):
        self._check()
        if self._native():
            if self._native().surface!="editor" or target is not None:
                raise ValueError("Select code in the active editor")
            editor=self._native()
            editor.edit(self.teaching.focus_code(editor.text,text) if focus and self.teaching else text,**kw)
            return self.writer.shots[-1]
        self._ready()
        loc=target if target is not None else self.page.get_by_text(text,exact=False).first
        if isinstance(loc,str):
            loc=self.page.locator(loc)
        if isinstance(loc,Locator) and loc.page is not self.page:
            raise ValueError("Switch to the target window before using its locator")
        if focus and self.teaching:
            text=self.teaching.focus_code(loc.text_content(),text)
        loc.scroll_into_view_if_needed()
        coords=loc.evaluate("""(el, text)=>{
          const tree=document.createTreeWalker(el,NodeFilter.SHOW_TEXT), nodes=[];
          let n,full='';
          while(n=tree.nextNode()){nodes.push([n,full.length]);full+=n.data}
          const at=full.indexOf(text);
          if(at<0 || !text)throw Error('Text not found');
          const range=document.createRange();
          for(const [node,start] of nodes){
            if(start<=at && at<start+node.length)range.setStart(node,at-start);
            if(start<at+text.length && at+text.length<=start+node.length)range.setEnd(node,at+text.length-start);
          }
          const rects=Array.from(range.getClientRects()).filter(r=>r.width);
          const a=rects[0], b=rects.at(-1), r=el.getBoundingClientRect();
          const pos=(x,y)=>[(x-r.left-el.clientLeft)/(r.width-2*el.clientLeft),
                             (y-r.top-el.clientTop)/(r.height-2*el.clientTop)];
          return [pos(a.left+1,a.top+a.height/2),pos(b.right-1,b.top+b.height/2)];
        }""",text)
        result=self._act('select',loc,position=coords[0],end_position=coords[1],selected_text=text,**kw)
        box=self.page.evaluate('''()=>{const r=getSelection().getRangeAt(0).getBoundingClientRect();
            return [r.left/innerWidth,r.top/innerHeight,r.width/innerWidth,r.height/innerHeight]}''')
        geometry=result['geometry']
        if self.teaching and box[2]>0 and box[3]>0 and min(box[:2])>=0 and box[0]+box[2]<=1 and box[1]+box[3]<=1:
            self._proof[str(len(self.writer.shots))]="verified selection"
        geometry.update(action='code_selection',context=geometry['box'],box=box,role='code')
        return result

    @contextmanager
    def scene(self,*,caption='',narration=None,hold=None,stage=None):
        """Capture native sync Playwright calls once, including intervening screen changes."""
        self._check()
        stages=labels(self.teaching,stage)
        if self._native():
            raise ValueError("Switch to a browser before starting a Playwright scene")
        p,c=self.page,self.cap
        self.guard.require_result()
        self.guard.inspect(p)
        self._ready()
        if hold=='auto':
            hold=None
        if hold is not None and not .05<=hold<=60:
            raise ValueError('Hold must be between 0.05 and 60 seconds')
        plain(caption)
        caption = clean(caption)
        line=self._plan_line(narration)
        self.inside=True
        c.keystrokes=[]
        start=c.elapsed
        c.toolbar.sync(p)
        def snap():
            idx=c.add(p.screenshot(type='jpeg',quality=94,scale='css'))
            c.cursor_samples[idx]=p.evaluate('()=>{let s=window.__tourCursor;return s&&!s.hidden?[s.x,s.y,s.kind]:null}')
            return idx
        try:
            first=snap()
            with p.screencast.start(on_frame=c.receive,size=c.viewport,quality=93):
                yield p
            self._ready()
            last=snap()
            a,b=c.cursor_samples[first],c.cursor_samples[last]
            if a and b and a[:2]!=b[:2]:
                path=list(trajectory(*a[:2],*b[:2],self.scale,self.plan['cursor_speed'],self.fps))
                for x,y in path:
                    c.cursor_overrides[len(c.timeline)]=(round(x),round(y),a[2])
                    c.hold(first,1/self.fps)
                p._tour_xy=b[:2]
            if b:
                c.cursor_samples[first]=b
            c.motion(first,last)
            c.toolbar.sync(p)
            delay=hold if hold is not None else max(.65,.35+len(plain(caption).split())/3)
            if self.teaching and hold is None:
                read,result=self.teaching._budget(stages,caption if c.captions else "")
                delay=max(delay,result,read-(c.elapsed-start))
            if line:
                delay=max(delay,line.duration+max(.35,self.export_defaults.get('breathing_room',.28)))
            geometry=dict(action='show',settled_at=c.elapsed-start,auto_hold=delay if hold is None else 0)
            timing.reading_pause(p,c,last,delay,snap,geometry,self.plan['pause_mode'])
            c.chapters.append((start,c.elapsed,caption))
            self.guard.observe(p, "scene")
            self._save('show',caption,narration,geometry,stages)
            self.writer.shots[-1]['explicit_hold']=hold is not None
        except Exception:
            self.guard.failed = True
            raise
        finally:
            self.inside=False
