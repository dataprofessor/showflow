import io
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

from showflow import keysound


class KeyboardTests(unittest.TestCase):
    def test_scene_clock(self):
        cap = SimpleNamespace(style={'intro':'Hello'}, fps=60, switches={2:30},
                              lengths={1:60,2:90}, edits={1:{},2:dict(speed=2,keystrokes=[[1,'space']])})
        self.assertEqual(list(keysound.events(cap)), [(4,'space')])

    def test_bank(self):
        events = [(i*.2, keysound.family(k)) for i,k in enumerate(['a','a',' ','Enter','Shift','End','#'])]
        a,b = io.BytesIO(),io.BytesIO()
        for out in (a,b):
            keysound.mix(out,events,.65)
        self.assertEqual(a.getvalue(),b.getvalue())
        self.assertTrue(any(a.getvalue()))
        self.assertNotEqual(a.getvalue()[:2000],a.getvalue()[9120:11120])
        for v in (-.1,1.1,True,float('nan')):
            with self.assertRaises(ValueError):
                keysound.volume(v)

    def test_browser_audio(self):
        from showflow.record import run
        from showflow.export import export
        def audio(path):
            return subprocess.check_output(['ffprobe','-v','error','-select_streams','a',
                    '-show_entries','stream=codec_name','-of','csv=p=0',str(path)]).strip()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'index.html'
            path.write_text('<input autofocus>')
            video = path.with_suffix('.mp4')
            from functools import partial
            from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
            from threading import Thread
            server = ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=tmp))
            Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            run(dict(url=f'http://127.0.0.1:{server.server_port}/',project=True,fps=30,cursor_speed=3),
                [dict(action='type',target='input',value='a 2',delay_ms=95,result='a 2')],video)
            project = video.with_suffix('.project')
            notes = json.loads((project/'timeline.json').read_text())[0]['keystrokes']
            self.assertEqual([g for _,g in notes],['letter','space','symbol'])
            self.assertGreater(notes[2][0]-notes[0][0],.15)
            self.assertEqual(audio(video),b'aac')
            export(project,video,draft=True,keyboard_volume=0)
            self.assertFalse(audio(video))
            export(project,video,draft=True)
            self.assertEqual(audio(video),b'aac')
