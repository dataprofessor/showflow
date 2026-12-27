from pathlib import Path
import json
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
import tempfile
import unittest
from types import SimpleNamespace
from showflow.camera import tracking_edit,plan_shots,render_camera,project
from showflow.targets import placement
from showflow.review import observations
from showflow.polish import resize_icons,style
from PIL import Image
from showflow.layout import Layout,matte


class FocusTests(unittest.TestCase):
    def test_low_target_and_panel(self):
        edit=dict(caption='Select',geometry=dict(event=1,action='click',role='control',box=[.4,.9,.1,.05],
                                pointer=[.45,.93],wrong_panel=True,expected='text',shape='hand'))
        self.assertEqual(placement('auto',edit,None,60),'top-center')
        self.assertEqual(placement('left',edit,None,60),'left')
        cap=SimpleNamespace(fps=60,edits={1:edit},lengths={1:120},style=style({}),camera={},
              positions={1:'center'},captions=True,layout=Layout.from_plan({}))
        issues=observations(cap)[0]['issues']
        self.assertEqual(len(issues),3)
        self.assertIn('Possible caption overlap with the interaction target',issues)
        edit['caption']=''
        self.assertNotIn('Possible caption overlap with the interaction target',observations(cap)[0]['issues'])

    def test_code_frame(self):
        box=[.56,.22,.39,.32]
        edit=tracking_edit(dict(geometry=dict(event=1,action='scroll',role='code',box=box)),
                           [(None,(20,30,'arrow'))],60,dict(width=3840,height=1984))
        shot=plan_shots([edit],[260],60)[1]
        self.assertGreater(shot.focus[0],.7)
        self.assertGreater(shot.delay,60)
        x,y,w,h=project(box,shot,150)
        self.assertLessEqual(x+w,1)
        self.assertLessEqual(y+h,1)
        self.assertIn('crop=',render_camera(shot,3840,1984,60))
        self.assertAlmostEqual(project(box,shot,259)[0],box[0])

    def test_background_and_cursor(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'art.png'
            Image.new('RGB',(32,32),'green').save(path)
            layout=Layout.from_plan(dict(background_image=path))
            self.assertTrue(matte(layout.background,layout.browser_padding,1)[0])
            self.assertTrue(matte('#223344,#112233',64,1)[0])
        sprite=Image.new('RGBA',(144,144))
        sprite.putpixel((60,60),(255,255,255,255))
        raw=resize_icons({'hand':sprite.tobytes()},1.4)['hand']
        self.assertGreater(Image.frombytes('RGBA',(144,144),raw).getpixel((60,60))[3],100)

    def test_form_and_shortcuts(self):
        from showflow.record import run
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/'page.html'
            path.write_text('<form style="position:fixed;bottom:30px;left:42%"><input></form>')
            server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=tmp))
            Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            plan=dict(url=f'http://127.0.0.1:{server.server_port}/page.html',browser_frame='none',camera='smart',caption_align='auto',
                      captions=True,shortcuts=True,qa=True,project=True,cursor_speed=3,fps=30)
            steps=[dict(action='fill',target='input',value='Ada',caption='Name',lead=.25,hold=.5),
                   dict(action='press',target='input',key='Control+a',caption='Select',lead=.2,hold=.9)]
            run(plan,steps,root/'form.mp4')
            info=json.loads((root/'form.json').read_text())
            saved=json.loads((root/'form.project'/'project.json').read_text())
            self.assertTrue(saved['layered'])
            self.assertTrue(any(pos for _,_,pos in saved['scenes'][0]['runs']))
            self.assertEqual(info['positions']['1'],'top-center')
            self.assertEqual(info['steps'][0]['geometry']['role'],'form')
            self.assertTrue((root/'form.qa.html').exists())
            self.assertEqual(info['steps'][1]['geometry']['shortcut'],'Control+a')
