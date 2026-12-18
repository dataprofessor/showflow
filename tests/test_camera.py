import shutil
import subprocess
import unittest
from types import SimpleNamespace
from playwright.sync_api import sync_playwright
from showflow.camera import plan_shots
from showflow.record import change_page_zoom, ready


class CameraTests(unittest.TestCase):
    def test_native_editor_zoom(self):
        from showflow.camera import Shot,editor_camera
        from showflow.pipeline import project_track
        shot=Shot(1.2,1.2,0,0,0,60,(.4,.25),(.4,.25))
        edit=dict(native=True,geometry={'editor_bounds':[.3,.1,.98,.6]})
        local,pane=editor_camera(shot,edit,(1000,600))
        self.assertEqual(pane,(300,60,980,360))
        points=[(100,200,'arrow'),(400,160,'text'),(400,420,'text')]
        track=project_track(list(enumerate(points)),local,(1000,600),(1000,600),pane)
        self.assertEqual([p for _,p in track],[points[0],(420,180,'text'),points[2]])
        self.assertEqual(editor_camera(shot,{'native':True},(1000,600)),(None,None))
        self.assertEqual(editor_camera(shot,{},(1000,600)),(shot,None))

    def test_tracking(self):
        from showflow.camera import tracking_edit
        viewport=dict(width=1920,height=992)
        def edit(x,previous=None):
            frames=[(None,(500,400,'arrow'))]*60+[(None,(x,400,'hand'))]*120
            return tracking_edit({},frames,60,viewport,previous)
        first=edit(260)
        self.assertLess(first['camera_delay'],1)
        prior=plan_shots([first],[180],60,final=False)[1]
        near=edit(320,prior)
        far=edit(1500,prior)
        shots=plan_shots([first,near,far],[180]*3,60)
        self.assertEqual(shots[2].rise,0)
        self.assertEqual(shots[3].origin,shots[2].focus)
        self.assertGreater(shots[3].focus[0],shots[3].origin[0])
        self.assertEqual(shots[3].start,shots[3].target)
        self.assertGreater(shots[3].fall,0)

    def test_keys(self):
        shots=plan_shots([{}, {}, {}],[180,200,210],60,1.25)
        self.assertEqual(shots[1].fall,0)
        self.assertEqual((shots[2].rise,shots[2].fall),(0,0))
        self.assertEqual(shots[3].rise,0)
        self.assertGreater(shots[3].fall,0)
        self.assertEqual(shots[1].target,shots[2].start)
        self.assertFalse(plan_shots([{}],[120],60))
        with self.assertRaises(ValueError):
            plan_shots([dict(camera=4)],[180],60)

    def test_pixel_continuity(self):
        edits=[dict(camera=z,camera_delay=.2) for z in [1.20,1.20,1.32]]
        shots=plan_shots(edits,[90]*3,30)
        rows=[]
        for shot in shots.values():
            raw=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                'color=black:s=640x120:r=30','-vf',
                'drawbox=x=440:y=0:w=60:h=120:color=white:t=fill'+shot.filter()+
                ',crop=640:2:0:60,format=gray','-frames:v','90','-f','rawvideo','-'])
            rows.extend(sum(raw[i+320:i+640])/255 for i in range(0,len(raw),1280))
        self.assertEqual(len(rows),270)
        self.assertAlmostEqual(rows[0],rows[-1],delta=.1)
        for boundary in [90,180]:
            self.assertAlmostEqual(rows[boundary-1],rows[boundary],delta=.1)
        self.assertGreater(max(rows),rows[0]*1.3)
        self.assertLess(max(abs(b-a) for a,b in zip(rows,rows[1:])),1.5)
        self.assertTrue(all(b>=a-.1 for a,b in zip(rows[:233],rows[1:234])))

    def test_layout_ramp(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page()
            page._scale=1
            page.set_content('<button style="width:100px">Test</button>')
            ready(page,dict(zoom=.9))
            widths=[]
            cap=SimpleNamespace(fps=30,hold=lambda image,d: widths.append(image))
            change_page_zoom(page,dict(zoom=1.25),cap,lambda: page.locator('button').bounding_box()['width'])
            self.assertEqual(widths,sorted(widths))
            self.assertAlmostEqual(widths[-1],125,delta=.1)
            self.assertLess(max(b-a for a,b in zip(widths,widths[1:])),2.2)
            browser.close()
