import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from playwright.sync_api import sync_playwright
from showflow.gestures import progress, scroll_entry, scroll, type_text
from showflow.instructions import compile_plan
from showflow.record import ready, run
from showflow.export import export, retime


class ProjectTest(unittest.TestCase):
    def test_instructions(self):
        plan=compile_plan('Open https://example.org/\nClick button "Go"\nExpect "Home"\nPause 3 seconds')
        self.assertEqual(plan['steps'][0]['expect'],{'text':'Home'})
        self.assertEqual(plan['steps'][0]['hold'],3)
        with self.assertRaises(ValueError):
            compile_plan('Open https://example.org/\nGuess the next action')

    def test_profiles(self):
        for name in ('trackpad','smooth','wheel'):
            y=[progress(i/100,name) for i in range(101)]
            self.assertEqual((y[0],y[-1]),(0,1))
            self.assertEqual(y,sorted(y))

    def test_timing(self):
        scene=dict(runs=[[10,'ff',None]],bars=[[0,'a'],[4,'b']])
        frames,bars=retime(scene,dict(speed=2,hold=.5),60)
        self.assertEqual((len(frames),bars),(35,[(0,'a'),(2,'b')]))

    def test_panel(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page()
            page.set_content('<input><aside style="width:230px;height:300px;overflow:auto"><div style="height:1200px"></div><b>End</b></aside><div style="height:1600px"></div>')
            page._scale=1
            ready(page,dict(zoom=1.25))
            target=page.locator('b')
            point=scroll_entry(target)
            self.assertLess(point[0],300)
            page.mouse.move(*point)
            cap=SimpleNamespace(scale=1,fps=30,hold=lambda *args:None)
            scroll(page,target,cap,4,lambda:None)
            self.assertEqual(page.evaluate('scrollY'),0)
            self.assertGreater(page.locator('aside').evaluate('el=>el.scrollTop'),0)
            type_text(page.locator('input'),dict(value='abc'),300,0)
            self.assertEqual(page.locator('input').input_value(),'abc')
            browser.close()

    def test_preset(self):
        from showflow.preferences import apply_preset
        style=apply_preset(dict(preset='dataprofessor',fps=30))
        self.assertEqual((style['resolution'],style['fps'],style['camera']),('4k',30,'smart'))
        self.assertEqual(style['caption_transparency'],.42)
        self.assertEqual(style['caption_align'], 'bottom-left')
        self.assertEqual(style['badge_color'],'#3A8EEE')
        self.assertTrue(style['captions'])
        self.assertNotIn('captions',apply_preset({}))

    def test_reexport(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            html=root/'test.html'
            html.write_text('<button onclick="this.innerText=123">Test</button>')
            server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=d))
            Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            plan=dict(project=True,badge_color='dataprofessor-blue',caption_font='ubuntu',encoder='cpu',os='ubuntu',url=f'http://127.0.0.1:{server.server_port}/test.html',fps=30)
            step=dict(action='click',target='button',expect='text=123',lead=.2,hold=.2,
                      cursor_speed=4,caption='Try it')
            out=root/'movie.mp4'
            run(plan,[step],out)
            html.unlink()
            source=out.with_suffix('.project')
            stats=export(source,root/'again.mp4',encoder='cpu')
            self.assertEqual(stats['cache_hits'],1)
            self.assertEqual(stats['caption_fonts'],['ubuntu'])
            self.assertEqual(stats['badge_color'],'#3A8EEE')
            self.assertEqual(out.read_bytes(),(root/'again.mp4').read_bytes())
            stats=export(source,root/'alt.mp4',captions=True,cursor='mac',camera=1.2,encoder='cpu')
            self.assertEqual(stats['cache_hits'],0)
            draft=export(source,root/'draft.mp4',draft=True,workers=2,camera='smart',encoder='cpu')
            self.assertEqual(draft['fps'],30)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
                page=browser.new_page()
                page.set_content((source/'editor.html').read_text())
                page.locator('#file').set_input_files(source/'timeline.json')
                field=page.locator('input[type=text]')
                field.fill('Edited')
                page.locator('select').select_option('inter')
                with page.expect_download() as download:
                    page.locator('#save').click()
                timeline=download.value.path()
                self.assertEqual(json.loads(timeline.read_text())[0]['caption'],'Edited')
                stats=export(source,root/'scene.mp4',captions=True,timeline=timeline,encoder='cpu')
                self.assertEqual(stats['caption_fonts'],['inter'])
                stats=export(source,root/'override.mp4',captions=True,timeline=timeline,
                             caption_font='serif',badge_color='#123456',encoder='cpu')
                self.assertEqual(stats['badge_color'],'#123456')
                self.assertEqual(stats['caption_fonts'],['serif'])
                self.assertEqual(stats['cache_hits'],0)
                browser.close()
