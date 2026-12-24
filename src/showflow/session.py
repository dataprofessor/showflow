"""Synchronous scene capture on the existing layered video clock."""
from contextlib import contextmanager, ExitStack
from pathlib import Path
import json
import math
import re
import tempfile
import uuid
from time import monotonic
from .observation import outcomes, wait_stable
from playwright.sync_api import sync_playwright, Locator

from .api import Browser, Camera, Caption, Cursor, Audio, Project, export
from .capture import Capture
from .toolbar import Toolbar
from .record import POINTER, ready, run_step, cursor_speed, trajectory
from .pipeline import sprites
from .project import Project as Writer
from .browser_runtime import launch_checked
from .preferences import page_zoom
from . import keysound
from .evidence import Guard, origin, sidecar
from .privacy import Privacy, scrub, clean


class Recorder:
    def __init__(self, project=None, *, page=None, resolution='4k', fps=60, browser=Browser(), environment=None, terminal_transparency=0.0,
                 camera=Camera(), cursor=Cursor(), captions=Caption(), audio=Audio(), authenticity="strict",
                 provenance=False, pace="natural", privacy=Privacy(), diagnostics=False, isolated=False, quality_check=None, **options):
        if not isinstance(privacy, Privacy):
            raise TypeError("Use Privacy(mode='mask' or 'blur', selectors=(... ,))")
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
        if camera.mode not in ('smart','off','fixed') or not 1<=camera.max_zoom<=3:
            raise ValueError('Choose smart, fixed or off and max_zoom between 1 and 3')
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
        if options.get("background") == "auto":
            options.pop("background")
        if type(terminal_transparency) not in (int, float) or not 0 <= terminal_transparency <= 1:
            raise ValueError("terminal_transparency must be a number from 0 to 1")
        self.terminal_transparency = terminal_transparency
        self.terminal_background = options.pop("terminal_background", None)
        if self.terminal_background is not None and not re.fullmatch(r"#[a-fA-F0-9]{6}", str(self.terminal_background)):
            raise ValueError("Use a #RRGGBB terminal_background")
        self.plan=dict(options,**captions.options(),cursor_style=style,cursor_speed=cursor_speed(cursor.speed),
                       os=os_name,browser_frame=browser.name,theme=browser.theme,zoom=page_zoom(browser.zoom),
                       keyboard_volume=keysound.volume(audio.keyboard_volume) if audio.keyboard else 0,
                       click_sounds=audio.clicks,pace=pace,optional_captions=True)
        if cursor.movement=='direct':
            self.plan['motion']=dict(curve=0,overshoot=0,vary_clicks=False,approach=0)
        self.desktop=None
        self.script={}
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
                    frame.evaluate("window.__sfPrivacy?.dispose()")
            p.evaluate("""()=>{window.__tourCursor?.dispose?.();
              delete window.__sfPageFit;
              const z=window.__recorderZoom;
              if(z){document.documentElement.style.setProperty('zoom',...z);delete window.__recorderZoom}}""")
            if p.viewport_size!=viewport:
                p.set_viewport_size(viewport)

    def _ready(self):
        self.page.evaluate(self.privacy._script())
        ready(self.page,self.plan)

    def _save(self,action,caption,narration,geometry):
        w=self.writer
        w.actions.append(action)
        w.captions.append(scrub(caption))
        mode=self.camera.mode
        shot=dict(geometry=geometry,camera={'smart':'smart','fixed':self.camera.max_zoom,'off':1}[mode],
                  max_zoom=self.camera.max_zoom,smooth=self.camera.smooth)
        if self.plan['click_sounds'] and action=='click':
            shot['click_sound']=geometry['event']
        if self.cap.keystrokes:
            shot['keystrokes']=sorted(self.cap.keystrokes)
        w.shots.append(shot)
        if narration:
            narration = clean(narration)
            self.script[str(len(w.shots))]=dict(text=narration) if isinstance(narration,str) else narration

    def _finish(self):
        if self.active:
            if self.inside or not self.writer.shots:
                raise ValueError('Finish at least one complete scene before exporting')
            self.cap.close()
            if self.guard.failed:
                self.guard.reject("Cannot finish a failed capture")
            self.guard.require_result()
            self.writer.info["evidence"] = dict(
                self.guard.report(), presentation=dict(
                    frame=self.plan["browser_frame"], camera=self.camera.mode, redaction=self.privacy.mode,
                    cursor=self.plan["cursor_style"], captions=self.plan["captions"],
                    keyboard_volume=self.plan["keyboard_volume"]))
            self.writer.finish()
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
        if self.desktop:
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
        result["needs_review"] = bool(result["warnings"] or result["status"] == "failed" or
            self._quality is None or result["qa_flags"] or
            any(row["status"] == "inconclusive" for row in result["scenes"]))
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
        metadata = {}
        result = export(self.project, output, provenance=enabled, _review=metadata, **options)
        if options.get("preflight"):
            return result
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

    def open_editor(self, path):
        if self.isolated:
            raise ValueError("Isolated capture only records the browser page")
        self._check()
        if self.external or self.desktop or self.writer.shots:
            raise RuntimeError("Open the editor first in a new Recorder")
        from .studio import Studio
        self.desktop = Studio(self._pw, self.project.root, self.fps, self.environment)
        self.desktop.editor(path)

    def _studio(self):
        self._check()
        if not self.desktop:
            raise RuntimeError("Call open_editor first")
        return self.desktop

    def open_terminal(self, *, shell=None):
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

    def run(self, command, *, check=True, timeout=30, expect_output=None):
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

    def layout(self, mode):
        self._studio().layout(mode)

    def replace(self, old, new):
        self._studio().replace(old, new)

    def save(self):
        self._studio().save()

    def open(self,url,**scene):
        if self.desktop:
            return self._studio().open(url, **scene)
        self._check()
        self.guard.require_result()
        if self.guard.enabled:
            origin(url)
        self.page.goto(url,wait_until='domcontentloaded')
        self.page.locator('body').wait_for(state='attached')
        if "ready_selector" in scene:
            self.page.locator(scene.pop("ready_selector")).wait_for(state="visible")
        self.guard.inspect(self.page)
        if self.plan["pace"] != "adaptive":
            scene.setdefault("hold", 1.6)
        return self._act('show','body',overview=True,park_after=False,**scene)

    def _act(self,action,target,*,caption='',narration=None,**options):
        self._check()
        if not isinstance(caption,str) or '\n' in caption:
            raise ValueError('Use a single-line caption')
        p=self.page
        self.guard.require_result()
        self.guard.inspect(p)
        self._ready()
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
                narration = caption
        caption = scrub(caption)
        step=dict(options,action=action,target=target,caption=caption)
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
        self._save(action,caption,narration,stat['geometry'])
        return stat

    def expect_text(self, text, *, timeout=5000):
        """Require visible text in the viewport, without saving the text."""
        from time import monotonic
        self._check()
        try:
            if not text.strip() or not self.guard.events or self.desktop:
                raise ValueError("Supply visible text after a browser action")
            match = self.page.get_by_text(text, exact=True).filter(visible=True)
            deadline = monotonic() + timeout / 1000
            while not match.evaluate_all("""nodes => nodes.some(node => {
                const r = node.getBoundingClientRect();
                return r.width && r.height && r.right > 0 && r.bottom > 0 &&
                    r.left < innerWidth && r.top < innerHeight;
            })"""):
                if monotonic() >= deadline:
                    self.guard.reject("Expected text did not appear in the viewport")
                self.page.wait_for_timeout(50)
            self.guard.inspect(self.page)
            self.guard.check_text_change(text)
            self.guard.events[-1]["outcome"] = "text in viewport"
            self._expectations.setdefault(len(self.guard.events), []).append(text)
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

    def highlight(self,text,*,target=None,**kw):
        self._check()
        self._ready()
        loc=target if target is not None else self.page.get_by_text(text,exact=False).first
        if isinstance(loc,str):
            loc=self.page.locator(loc)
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
        geometry.update(action='code_selection',context=geometry['box'],box=box,role='code')
        return result

    @contextmanager
    def scene(self,*,caption='',narration=None,hold=None):
        """Capture native sync Playwright calls once, including intervening screen changes."""
        self._check()
        p,c=self.page,self.cap
        self.guard.require_result()
        self.guard.inspect(p)
        self._ready()
        if hold is not None and not .05<=hold<=60:
            raise ValueError('Hold must be between 0.05 and 60 seconds')
        caption = scrub(caption)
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
            delay=hold if hold is not None else max(.65,.35+len(caption.split())/3)
            c.hold(last,delay)
            c.chapters.append((start,c.elapsed,caption))
            self.guard.observe(p, "scene")
            self._save('show',caption,narration,{'action':'show'})
        except Exception:
            self.guard.failed = True
            raise
        finally:
            self.inside=False
