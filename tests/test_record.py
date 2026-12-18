from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import json
import subprocess
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image
from showflow.capture import Capture
from showflow.record import run, cursor_speed, travel_time, trajectory


class TestRecorder(unittest.TestCase):
    def test_cursor_path(self):
        for fps in (30,60):
            points = list(trajectory(0,0,1600,0,2,.5,fps))
            self.assertEqual(len(points),round(1.04*fps))
            self.assertEqual(points[-1],(1600,0))
            self.assertTrue(all(a[0]<b[0] for a,b in zip(points,points[1:])))
            self.assertLess(max(b[0]-a[0] for a,b in zip(points,points[1:])),3200/len(points))
        self.assertEqual(list(trajectory(5,5,5,5,1,.5,60)),[])

    def test_speed(self):
        for invalid in (0, -1, None, True, 'nan', 'inf', 'fast'):
            with self.assertRaises(ValueError):
                cursor_speed(invalid)
        self.assertAlmostEqual(travel_time(800, cursor_speed('0.5')), 2*travel_time(800,1))
        self.assertLess(travel_time(100,1), travel_time(800,1))

    def test_gate_preserves_raw_frames(self):
        with tempfile.TemporaryDirectory() as d:
            cap = Capture(d)
            for i, color in enumerate(['red','red','white','white']):
                buf = BytesIO()
                Image.new('RGB',(144,90),color).save(buf, format='JPEG')
                cap.save(i, i*.2 if i < 3 else 3, buf.getvalue())
            cap.close()
            self.assertEqual([i for i,t in cap.keyframes],[0,2,3])
            self.assertEqual(len(list(Path(d).glob('*.jpg'))),4)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            html = Path(d)/'demo.html'
            html.write_text("""<label>Name <input></label>
            <button onclick="setTimeout(()=>document.querySelector('p').textContent =
            document.querySelector('input').value,150)">Preview</button>
            <p></p><div style="height:1600px"></div><h2>End</h2>""")
            video = html.with_suffix('.mp4')
            server = ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=d))
            Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            plan = dict(cursor_speed=.7,url=f'http://127.0.0.1:{server.server_port}/demo.html',timeout_ms=4000)
            steps = [
                dict(action='fill',target='#missing',fallback=dict(role='textbox',name='Name'),
                     value='Ada',caption='Enter a name.'),
                dict(action='press',target='input',key='End',caption='Move to the end.'),
                dict(action='click',cursor_speed=.45,target=dict(role='button',name='Preview'),
                     expect='p:has-text("Ada")',caption='Check the preview.'),
                dict(action='scroll',target='h2',caption='Finish the walkthrough.')]
            run(plan, iter([dict(steps[0],from_path="/wrong")] + steps),video,interactive=True,review=True)
            self.assertTrue(video.with_suffix(".recovery.jpg").exists())
            self.assertTrue(list(video.with_suffix(".review").glob("*.jpg")))
            self.assertEqual(json.loads(video.with_suffix(".accepted.json").read_text())["steps"],steps)
            log=json.loads(video.with_suffix('.json').read_text())
            self.assertEqual([st['cursor_speed'] for st in log['steps']],[.7,.7,.45,.7])
            self.assertTrue(log['steps'][0]['fallback'])
            self.assertEqual(log['status'],'complete')
            data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                                                    '-of','json',str(video)]))['streams'][0]
            self.assertEqual((data['width'],data['height'],data['r_frame_rate']),(1920,1080,'60/1'))
            self.assertAlmostEqual(float(data['duration']),log['playback_s'],delta=.08)
