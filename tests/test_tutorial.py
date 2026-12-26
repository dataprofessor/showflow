import json
from pathlib import Path
import tempfile
import unittest
import venv
from showflow.lab_session import Workspace
from showflow.preferences import load_profile
from showflow.repair import issues,suggest
from showflow.tutorial import plan_goal
from showflow.verify import verify,require_verified


class TutorialTests(unittest.TestCase):
    def test_app_zoom(self):
        from showflow.lab_session import app_zoom
        self.assertEqual(app_zoom({},{}),1.5)
        self.assertEqual(app_zoom({'app_zoom':'125%'},{}),1.25)
        self.assertEqual(app_zoom({'zoom':1.2},{}),1)
        self.assertEqual(app_zoom({},{'zoom':1.3}),1)
        with self.assertRaises(ValueError):
            app_zoom({'app_zoom':'400%'},{})

    def test_terminal_and_browser_handoff(self):
        profile=load_profile()
        for goal in ('Run a Streamlit app locally', 'Run a CSV bar chart with Streamlit',
                     'Run a Streamlit app from GitHub locally'):
            plan=plan_goal(goal,profile)
            rows=plan['outline']
            terminals=[s for s in rows if s['surface']=='terminal']
            self.assertTrue(terminals)
            self.assertEqual({s['terminal_mode'] for s in terminals},{'standalone'})
            self.assertEqual(next(s for s in rows if s['surface']=='app')['transition'],'mission-control')
            self.assertNotIn('VS Code',plan['references_needed'])
        cli=plan_goal('Turn a CSV into a Streamlit bar chart, terminal only',profile)
        self.assertEqual([s['surface'] for s in cli['scenes']],['terminal','app'])
        self.assertNotIn('term',cli['scenes'][0]['sources'])
        self.assertEqual(cli['scenes'][0]['terminal_mode'],'standalone')
        code=plan_goal('Show app.py in VS Code then run Streamlit locally',profile)
        launch=next(s for s in code['outline'] if s.get('stage')=='launch')
        self.assertEqual(launch['terminal_mode'],'integrated')
        self.assertEqual(code['app_transition'],'mission-control')
        self.assertEqual(plan_goal('Show CLI commands',profile)['outline'][-1]['tool'],'Terminal')

    def test_plan_every_window_change(self):
        profile=load_profile()
        for goal, expected in [
            ('Run a Streamlit app from GitHub locally', ['clone','localhost']),
            ('Show analysis.ipynb then build a Streamlit chart', ['editor','app']),
            ('Run FastAPI locally', ['localhost']),
            ('Tour Python docs', []),
        ]:
            plan=plan_goal(goal,profile)
            self.assertEqual([s.get('stage',s['surface']) for s in plan['outline']
                              if s.get('transition')=='mission-control'],expected)
        recipe=plan_goal('Plot CSV data in a Streamlit bar chart',profile)
        self.assertEqual([s['surface'] for s in recipe['scenes'] if 'transition' in s],['app'])

    def test_routes(self):
        profile=load_profile()
        plan=plan_goal("Plot CSV data in a Streamlit bar chart",profile)
        self.assertEqual(plan['scenes'][-1]['tooltip'],['Thursday','242'])
        self.assertFalse(plan_goal('Tour Streamlit docs',profile)['requires_execution'])
        self.assertNotIn('scenes',plan_goal('Streamlit line chart from CSV',profile))

    def test_recording_tools(self):
        from showflow.notebook_route import colab_url
        profile=load_profile()
        url='https://github.com/googlecolab/colabtools/blob/main/notebooks/colab-github-demo.ipynb'
        plan=plan_goal('Show '+url,profile)
        self.assertEqual(plan['outline'][-1]['tool'],'Google Colab')
        self.assertEqual(plan['notebook_url'],'https://colab.research.google.com/github/'+url.split('.com/')[1])
        self.assertEqual(colab_url(plan['notebook_url']),plan['notebook_url'])
        self.assertIsNone(plan_goal('Open analysis.ipynb',profile)['notebook_url'])
        for path in ['local.ipynb','https://github.com.evil.net/user/repo/blob/main/a.ipynb','https://example.com/analysis.ipynb']:
            with self.assertRaises(ValueError):
                colab_url(path)
        app=plan_goal('Turn a CSV into a Streamlit bar chart',profile)
        self.assertEqual([s['tool'] for s in app['outline'][1:]],['VS Code','Bash','Browser'])
        self.assertEqual([s['surface'] for s in app['scenes']],['editor','editor','terminal','app'])
        self.assertTrue(app['scenes'][2]['launch'])
        self.assertFalse(any('.jp-' in s['target'] for s in app['scenes']))
        mixed=plan_goal('Show analysis.ipynb then build a Streamlit chart',profile)
        self.assertEqual([s['tool'] for s in mixed['outline'][1:]],['Google Colab','VS Code','Bash','Browser'])

    def test_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'prefs.json'
            f.write_text('{"recording":{"pace":"guided","theme":"light"}}')
            self.assertEqual(load_profile(f)['recording']['pace'],'guided')
            self.assertEqual(load_profile(f)['recording']['theme'],'light')
            f.write_text('{"recording":{"command":"bad"}}')
            with self.assertRaises(ValueError):
                load_profile(f)

    def test_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            env=root/'env'
            venv.create(env,with_pip=True)
            check=root/'check.py'
            check.write_text("print(42)")
            report=root/'report.json'
            verify(check,env,report,'42')
            require_verified(root,report)
            check.write_text('print(43)')
            with self.assertRaises(ValueError):
                require_verified(root,report)
            with self.assertRaises(ValueError):
                verify(check,env,report,'42')
            self.assertEqual(json.loads(report.read_text())['status'],'failed')

    def test_terminal_argument(self):
        with self.assertRaises(ValueError):
            Workspace(('','',''),'app.py && echo unwanted')

    def test_offline(self):
        edits=[dict(caption='A long line of text',camera=1.4)]
        qa=dict(scenes=[dict(scene=1,start=0,end=.5,position='bottom-right',
            issues=['Possible caption overlap with the interaction target',
                    'Interaction target extends beyond the visible page',
                    'Possible low caption contrast'])])
        flags=issues(edits,qa,'natural',True)
        suggest(edits,qa,flags)
        self.assertEqual(edits[0]['caption_align'],'top-right')
        self.assertEqual(edits[0]['camera'],1)
        self.assertGreater(edits[0]['hold'],0)
        self.assertLess(edits[0]['caption_transparency'],.45)
        edits[0]['explicit_hold']=True
        self.assertNotIn((1,'Short reading time'),issues(edits,qa,'natural',True))


class DesktopTests(unittest.TestCase):
    def test_toolbar_skips_desktop(self):
        from types import SimpleNamespace
        from showflow.toolbar import Toolbar
        bar=Toolbar(SimpleNamespace(scale=1,viewport={}),{})
        bar.sync(SimpleNamespace(_native=True))
        self.assertFalse(bar.events)
        self.assertEqual(bar.top,132)

    def test_desktop_frames(self):
        from io import BytesIO
        from types import SimpleNamespace
        from PIL import Image
        from showflow.pipeline import Pipeline
        full=BytesIO()
        Image.new('RGB',(1920,1080),'white').save(full,'JPEG')
        fake=SimpleNamespace(scale=1,page=SimpleNamespace(_native=True),
                             viewport={'width':1920,'height':992},data={},hashes={},review=False)
        Pipeline.save(fake,0,0,full.getvalue())
        self.assertEqual(len(fake.hashes),1)
        fake.page._native=False
        with self.assertRaises(ValueError):
            Pipeline.save(fake,1,0,full.getvalue())

    def test_vscode_window_continuity(self):
        editor=Workspace.window_key({'surface':'editor'})
        terminal=Workspace.window_key({'surface':'terminal'})
        self.assertEqual(editor,terminal)
        self.assertNotEqual(terminal,Workspace.window_key({'surface':'app'}))

    def test_click_before_terminal_input(self):
        from playwright.sync_api import sync_playwright
        from unittest.mock import patch
        import shutil
        from types import SimpleNamespace
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page()
            page.set_content("""<button autofocus>Code</button>
                <div class="xterm-screen" style="height:200px">
                  <div class="xterm-rows">lesson $</div>
                  <textarea class="xterm-helper-textarea"></textarea>
                </div><script>
                window.log=[];
                const field=document.querySelector('textarea');
                document.querySelector('.xterm-screen').onclick=()=>{
                    log.push('click');field.focus();
                };
                field.onfocus=()=>log.push('focus');
                </script>""")
            cap=SimpleNamespace(elapsed=0,snapshot=lambda:0)
            cap.hold=lambda frame,seconds:setattr(cap,'elapsed',cap.elapsed+seconds)
            def move(page,x,y,*args):
                page.mouse.move(x,y)
                return 20
            with patch('showflow.record.glide',side_effect=move):
                frames,click=Workspace(('','',''),'app.py').focus_terminal(page,cap,.5,{})
            self.assertEqual(page.evaluate('window.log'),['click','focus'])
            self.assertEqual(frames,20)
            self.assertGreater(cap.elapsed-click,.3)
            browser.close()
