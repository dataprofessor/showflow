import subprocess
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
from showflow.camera import tracking_edit, plan_shots, project
from showflow.pipeline import Pipeline


class Tracking(unittest.TestCase):
    def test_zoom_keeps_hotspot_and_size(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            cap=Pipeline(root,1,30,dict(steps=[{}],encoder='cpu',browser_padding=64),False)
            cap.viewport['height']=1080
            sprite=Image.new('RGBA',(144,144))
            sprite.paste('black',(60,60,72,72))
            cap.icons={'arrow':sprite.tobytes()}
            buf=BytesIO()
            bg=Image.new('RGB',(1920,1080),'white')
            bg.paste('#808080',(1300,0,1320,1080))
            bg.save(buf,'JPEG',quality=98)
            i=cap.add(buf.getvalue())
            cap.pointers[0]=(1300,540,'arrow')
            cap.hold(i,2.5)
            cap.chapters.append((0,cap.elapsed,''))
            out=root/'test.mp4'
            try:
                cap.submit(dict(camera=1.5,focus=(.5,.5),camera_delay=.15))
                cap.close()
                cap.render(out)
            finally:
                cap.abort()
            raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-vf',
                'crop=1000:8:800:538,format=gray','-f','rawvideo','-'])
            self.assertEqual(len(raw),75*8000)
            left,_,w,_=cap.layout.geometry(1)
            for n in range(75):
                row=raw[n*8000+6000:n*8000+7000]
                pixels=[x+800 for x,v in enumerate(row) if v<50]
                self.assertEqual(len(pixels),12,n)
                u=project((1300/1920,.5,0,0),cap.camera[1],n)[0]
                self.assertAlmostEqual(pixels[0],left+w*u,delta=1,msg=n)
                # The background stripe must move in lockstep with the cursor.
                edge=next(j+800 for j,v in enumerate(raw[n*8000:n*8000+1000]) if v<185)
                self.assertAlmostEqual(pixels[0],edge,delta=2,msg=n)

    def test_tracking_hold_and_reset(self):
        prev=SimpleNamespace(focus=(.45,.4),target=8/7)
        frames=[(None,(x,300,'arrow')) for x in [200]*30+list(range(201,222))]
        edit=dict(geometry=dict(role='content',action='hover',event=2,box=(.5,.36,.1,.1)))
        tracked=tracking_edit(edit,frames,30,dict(width=1920,height=1080),prev)
        self.assertEqual(tracked['focus'],prev.focus)
        self.assertEqual(tracked['camera'],prev.target)
        self.assertLess(tracked['camera_delay'],1)
        self.assertLess(tracked['camera_delay']+tracked['camera_ramp'],2)
        reset=tracking_edit(dict(edit,switch_in=True),frames,30,dict(width=1920,height=1080),prev)
        self.assertEqual(reset['camera'],1)
        self.assertNotEqual(reset['focus'],prev.focus)

    def test_tooltip_stays_visible(self):
        edit=dict(geometry=dict(role='content',action='hover',event=1,box=(.5,.4,.05,.1),
                                tooltip='value',tooltip_box=(.55,.3,.45,.2)))
        tracked=tracking_edit(edit,[],30,dict(width=1920,height=1080))
        self.assertEqual(tracked['camera'],1)
