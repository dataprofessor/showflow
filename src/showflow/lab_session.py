"""Ephemeral local VS Code workspace. Only trusted, verified files are copied."""
if __package__:
    from . import keysound
    from .mission import window_key
else:
    import keysound
    from mission import window_key
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
if __package__:
    from .credentials import child_env
else:
    from credentials import child_env
import tempfile
import time
if __package__:
    from .verify import require_verified
    from .preferences import zoom_factor
else:
    from verify import require_verified
    from preferences import zoom_factor


def app_zoom(plan,step):
    # Preserve explicit CSS zoom choices unless an app baseline is also requested.
    default=1 if 'zoom' in plan or 'zoom' in step else 1.5
    return zoom_factor(plan.get('app_zoom',default))


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]


@contextmanager
def studio(root,env,report,theme="dark",editor="desktop",scale=1,lesson=None):
    info=require_verified(root,report)
    py=str(env.resolve()/'bin/python')
    def version(*args):
        return subprocess.check_output([py,'-I',*args],text=True,timeout=20,env=child_env()).strip()
    if version('-V')!=info['python'] or version('-m','pip','freeze').splitlines()!=info['packages']:
        raise ValueError('Python environment changed. Verify again.')
    theme='light' if theme=='light' else 'dark'
    labport,appport=free_port(),free_port()
    while appport==labport:
        appport=free_port()
    token=secrets.token_hex(24)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'streamlit-demo'
        folder.mkdir()
        for name in info['files']:
            if not name.lower().endswith('.ipynb'):
                shutil.copyfile(root/name,folder/name)
        if lesson is not None:
            if __package__:
                from .presenter import prepare_edits
            else:
                from presenter import prepare_edits
            lesson['file']=prepare_edits(folder/lesson['app'],lesson['steps'])
        bindir=env.resolve()/'bin'
        import json
        if __package__:
            from .desktop import UI_SCALE, TOOLS
        else:
            from desktop import UI_SCALE, TOOLS
        local=TOOLS/'openvscode-1.109.5/bin/openvscode-server'
        server=os.environ.get('VSCODE_SERVER') or (local if local.is_file() else shutil.which('openvscode-server'))
        if editor=='web' and not server:
            raise RuntimeError('Run bash scripts/setup-vscode.sh or set VSCODE_SERVER to the server executable')
        ui=UI_SCALE if editor=="desktop" else 1
        settings={
            'window.titleBarStyle':'custom','window.restoreWindows':'none',
            'update.mode':'none','chat.disableAIFeatures':True,
            'workbench.settings.enableNaturalLanguageSearch':False,
            'workbench.colorTheme':'Default Light Modern' if theme=='light' else 'Default Dark Modern',
            'workbench.startupEditor':'none','workbench.tips.enabled':False,
            'workbench.secondarySideBar.defaultVisibility':'hidden',
            'editor.quickSuggestions':False,'editor.suggestOnTriggerCharacters':False,
            'editor.dragAndDrop':False,'editor.selectionHighlight':False,'editor.occurrencesHighlight':'off',
            'editor.fontSize':round(24/ui),'editor.minimap.enabled':False,'editor.lineHeight':round(36/ui),
            'editor.padding.top':round(32/ui),'editor.hover.enabled':False,
            'terminal.integrated.profiles.linux':{'Bash':{'path':'/bin/bash','args':['--noprofile','--norc']}},
            'terminal.integrated.defaultProfile.linux':'Bash',
            'terminal.integrated.env.linux':{'HISTFILE':'/dev/null','PATH':str(bindir)+':/usr/local/bin:/usr/bin:/bin','PS1':'$ '},
            'extensions.ignoreRecommendations':True,'terminal.integrated.gpuAcceleration':'off','terminal.integrated.fontSize':round(22/ui),
            'terminal.integrated.shellIntegration.enabled':False,
            'terminal.integrated.enablePersistentSessions':False,
            'telemetry.telemetryLevel':'off','extensions.autoCheckUpdates':False,
            'extensions.autoUpdate':False,'git.enabled':False}
        data=Path(tmp)/'data'
        for file in ([data/'User/settings.json'] if editor=='desktop' else [data/'data/User/settings.json',data/'data/Machine/settings.json',folder/'.vscode/settings.json']):
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_text(json.dumps(settings))
        tokenfile=Path(tmp)/'connection'
        tokenfile.write_text(token)
        child=dict(HOME=tmp,HISTFILE='/dev/null',PATH=str(bindir)+os.pathsep+os.environ.get('PATH',''),
                   LANG='C.UTF-8',SHELL='/bin/bash',USER='lesson',
                   PS1='$ ',STREAMLIT_SERVER_ADDRESS='127.0.0.1',
                   STREAMLIT_SERVER_PORT=str(appport),STREAMLIT_SERVER_HEADLESS='true',
                   STREAMLIT_BROWSER_GATHER_USAGE_STATS='false',STREAMLIT_THEME_BASE=theme,
                   STREAMLIT_SERVER_FILE_WATCHER_TYPE='none')
        if lesson and any(s['surface']=='terminal' for s in lesson['steps']) and not any(
                s['surface']=='editor' for s in lesson['steps']):
            from .terminal_lesson import TerminalLesson
            for name in ('GI_TYPELIB_PATH','XVFB','XDG_DATA_DIRS'):
                if name in os.environ:
                    child[name]=os.environ[name]
            with TerminalLesson(folder,child,scale,lesson.get('environment','macos')) as terminal:
                yield terminal,None,f'http://127.0.0.1:{appport}'
            return
        if editor=='desktop':
            if __package__:
                from .desktop import desktop
            else:
                from desktop import desktop
            with desktop(folder,data,child,scale) as endpoint:
                yield endpoint,None,f'http://127.0.0.1:{appport}'
            return
        if editor!='web':
            raise ValueError('Select desktop or web')
        proc=subprocess.Popen([str(Path(server).resolve()),'--host','127.0.0.1','--port',str(labport),
                               '--connection-token-file',str(tokenfile),'--server-data-dir',str(data),
                               '--telemetry-level','off'],
                               cwd=folder,env=child,start_new_session=True,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError('VS Code did not start. Check the lesson environment.')
                try:
                    with socket.create_connection(('127.0.0.1',labport),.2):
                        break
                except OSError:
                    time.sleep(.2)
            else:
                raise TimeoutError('VS Code startup')
            yield f'http://127.0.0.1:{labport}/?folder={folder}',token,f'http://127.0.0.1:{appport}'
        finally:
            # The server launcher spawns a node process and a separate pty host.
            try:
                os.killpg(proc.pid,signal.SIGTERM)
                proc.wait(4)
            except (ProcessLookupError,subprocess.TimeoutExpired):
                pass
            finally:
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()


class Workspace:
    """Switch between real browser pages without putting startup waits on the timeline."""
    def __init__(self,session,app_file,verified=None):
        self.verified=verified
        self.lab,self.token,self.app=session
        import re
        if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]*\.py',app_file):
            raise ValueError('Expected a simple Python filename')
        self.app_file=app_file
        self.active=None
        self.pages={}
        self.launched=False

    window_key = staticmethod(window_key)

    def open(self,browser,cap,plan,step):
        if __package__:
            from .record import ready,locate
            from .pipeline import Pipeline
        else:
            from record import ready,locate
            from pipeline import Pipeline
        from playwright.sync_api import expect
        if not isinstance(cap,Pipeline):
            raise ValueError('Use show, hover, click or scroll in a multi-page recording')
        name=step['surface']
        if name=='terminal' and getattr(self.lab,'_standalone',False):
            if self.active is not None and cap.page is not self.lab:
                cap.session.detach()
                cap.session=None
                cap.page=self.lab
            self.active=name
            return self.lab
        key=self.window_key(step)
        if key in self.pages:
            page=self.pages[key]
        else:
            density=cap.scale
            native=name in ('editor','terminal') and self.token is None
            if native:
                if __package__:
                    from .desktop import workbench,UI_SCALE
                else:
                    from desktop import workbench,UI_SCALE
                page=workbench(self.engine,self.lab,density)
                density*=UI_SCALE
            else:
                # Browser zoom changes the CSS viewport and device pixel ratio together.
                # Vega tooltips use viewport coordinates, so CSS zoom alone misplaces them.
                if name=='app':
                    density*=app_zoom(plan,step)
                context=browser.new_context(viewport={k:round(v/density) for k,v in cap.viewport.items()},
                    device_scale_factor=density,color_scheme=None if plan['theme']=='system' else plan['theme'])
                page=context.new_page()
            page.set_default_timeout(25000)
            page._accelerated=True
            page._layered=True
            page._scale=1
            page._density=density
            if name in ('editor','terminal'):
                # Authenticate off camera. Only the newly created verified folder is trusted.
                if not native:
                    context.request.get(self.lab+'&tkn='+self.token)
                    page.goto(self.lab,wait_until='domcontentloaded')
                item=page.locator('.explorer-viewlet').get_by_text(self.app_file,exact=True).first
                item.wait_for()
                dialog=page.locator('.monaco-dialog-box')
                from playwright.sync_api import TimeoutError as PlaywrightTimeout
                try:
                    dialog.wait_for(timeout=3000)
                except PlaywrightTimeout:
                    pass
                if dialog.is_visible():
                    expect(dialog).to_contain_text('streamlit-demo')
                    dialog.get_by_text('Yes, I trust the authors',exact=False).first.click()
                item.dblclick()
                page.locator('.monaco-editor .view-line').first.wait_for()
                if page.locator('.part.auxiliarybar:visible').count():
                    page.keyboard.press('Control+Alt+b')
                page.wait_for_timeout(950)
                page.keyboard.press('Escape')
                if native and 'Restricted Mode' in page.locator('body').inner_text():
                    # This new profile contains only the verified, temporary lesson folder.
                    page.locator('.titlebar [aria-label^="Toggle Panel"]:visible').first.click()
                    trust=page.locator('.monaco-dialog-box').filter(has_text='Creating a terminal process')
                    trust.get_by_text('Trust Folder & Continue',exact=True).click(timeout=8000)
                    expect(page.locator('.xterm-rows').first).to_contain_text('$',timeout=15000)
                # Finish trust setup off camera. Reveal the panel during the terminal scene.
                if page.locator('.part.panel:visible').count():
                    page.locator('.titlebar [aria-label^="Toggle Panel"]:visible').first.click()
                    page.locator('.part.panel:visible').first.wait_for(state='hidden')
                if native and plan.get('os','mac')=='mac' and cap.layout.browser_padding>=36:
                    if __package__:
                        from .macdesk import style_editor
                    else:
                        from macdesk import style_editor
                    style_editor(page)
                page.add_style_tag(content='.notifications-toasts {display:none!important}')
            elif name=='notebook':
                if __package__:
                    from .notebook_route import colab_url
                else:
                    from notebook_route import colab_url
                page.goto(colab_url(step['url']),wait_until='domcontentloaded')
            elif name=='app':
                if not self.launched:
                    raise ValueError('The terminal scene must launch the app first')
                page.goto(self.app,wait_until='domcontentloaded')
                page._app_zoom=density/cap.scale
                if page._app_zoom>1:
                    page.add_style_tag(content='[data-testid="stMainBlockContainer"]{padding-top:2rem!important}')
            elif name=='browser' and step['url'].startswith('https://'):
                page.goto(step['url'],wait_until='domcontentloaded')
            else:
                raise ValueError('Unknown surface')
            self.pages[key]=page
        page.bring_to_front()
        if getattr(cap,'page',None)!=page:
            prior=getattr(cap,'page',None)
            ratio=getattr(prior,'_density',cap.scale)/page._density
            page._tour_xy=[v*ratio for v in getattr(prior,'_tour_xy',[440,320])]
            ready(page,plan)
            page.evaluate("window.dispatchEvent(new Event('resize'))")
            if self.active is not None:
                if cap.session is not None:
                    cap.session.detach()
                cap.page=page
                cap.session=page.context.new_cdp_session(page)
        self.active=name
        if name == 'terminal':
            return page  # The target becomes visible during capture.
        target=locate(page,step['target'])
        target.wait_for(state='visible')
        if step.get('contains'):
            expect(target).to_contain_text(step['contains'],timeout=18000)
        if step.get('count_selector'):
            expect(page.locator(step['count_selector'])).to_have_count(step['count'],timeout=18000)

        page.wait_for_timeout(600)
        return page

    def reveal_terminal(self, page, cap, speed, opts, step):
        if __package__:
            from .integrated import reveal
            from .record import glide, locate
        else:
            from integrated import reveal
            from record import glide, locate
        from playwright.sync_api import expect
        def click(xy, shape, hover):
            glide(page, *xy, speed, cap, opts)
            cap.hold(cap.snapshot(), .14)
            page.wait_for_timeout(550)
            cap.hold(cap.snapshot(), hover)
            page.mouse.down()
            try:
                cap.hold(cap.snapshot(), .09)
            finally:
                page.mouse.up()
            page.wait_for_timeout(250)
            cap.hold(cap.snapshot(), .25)
        screen = reveal(page, click)
        expect(screen.locator('.xterm-rows')).to_contain_text('$',timeout=15000)
        if step.get('contains'):
            expect(locate(page, step['target'])).to_contain_text(step['contains'],timeout=18000)
        if step.get('count_selector'):
            expect(page.locator(step['count_selector'])).to_have_count(step['count'],timeout=18000)

    def focus_terminal(self,page,cap,speed,opts):
        if __package__:
            from .record import glide
        else:
            from record import glide
        from playwright.sync_api import expect
        screen=page.locator('.xterm-screen:visible').first
        field=screen.locator('.xterm-helper-textarea')
        expect(screen.locator('.xterm-rows')).to_contain_text('$',timeout=8000)
        # xterm positions its hidden input at the active cell, even while unfocused.
        x,y=field.evaluate('''el=>{
            const r=el.getBoundingClientRect(), panel=el.closest('.xterm-screen').getBoundingClientRect();
            return [Math.min(panel.right-12,Math.max(panel.left+24,r.right+32)),
                    Math.min(panel.bottom-8,Math.max(panel.top+10,r.top+r.height/2))];
        }''')
        frames=glide(page,x,y,speed,cap,opts)
        cap.hold(cap.snapshot(),opts.get('hesitation',.2))
        if not screen.evaluate('(el,[x,y])=>el.contains(document.elementFromPoint(x,y))',[x,y]):
            raise RuntimeError('Terminal input is covered')
        clicked=cap.elapsed
        page.mouse.down()
        try:
            cap.hold(cap.snapshot(),opts.get('press_ms',90)/1000)
        finally:
            page.mouse.up()
        expect(field).to_be_focused(timeout=2500)
        cap.hold(cap.snapshot(),.32)
        return frames,clicked

    def launch(self,page,cap,hide_typing):
        from urllib.parse import urlsplit
        if self.launched:
            raise ValueError('Already launched')
        from playwright.sync_api import expect
        field=page.locator('.xterm-screen:visible .xterm-helper-textarea').first
        expect(field).to_be_focused(timeout=1500)
        if hide_typing:
            page.evaluate('window.__tourCursor.hide()')
        if self.verified:
            if __package__:
                from .presenter import verify_saved
            else:
                from presenter import verify_saved
            verify_saved(*self.verified)
        command='streamlit run '+self.app_file
        if __package__:
            from .gestures import cadence
        else:
            from gestures import cadence
        for letter,duration in zip(command,cadence(command,135,17)):
            keysound.mark(cap,letter)
            page.keyboard.type(letter)
            page.wait_for_timeout(45)
            cap.hold(cap.snapshot(),duration)
        expect(page.locator('.xterm-screen:visible .xterm-rows').first).to_contain_text(command,timeout=3000)
        cap.hold(cap.snapshot(),.35)
        keysound.mark(cap,'Enter')
        page.keyboard.press('Enter')
        for _ in range(120):
            try:
                with socket.create_connection(('127.0.0.1',urlsplit(self.app).port),.2):
                    expect(page.locator('.xterm-screen:visible .xterm-rows').first).to_contain_text(self.app,timeout=5000)
                    self.launched=True
                    page.wait_for_timeout(320)
                    return
            except OSError:
                page.wait_for_timeout(120)
        raise RuntimeError('The terminal did not start Streamlit')
