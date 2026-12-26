import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from showflow.mission import configure,insert,endpoint
from io import BytesIO
from PIL import Image


class MissionTest(unittest.TestCase):
    def test_dock_at_both_scales(self):
        from showflow.mission import controls,place_dock
        for k in (1,2):
            _,dock=controls(k)
            self.assertEqual(dock.size,(489*k,78*k))
            self.assertEqual(dock.getpixel((0,0))[3],0)
            for j in range(8):
                x=(38+59*j)*k
                self.assertEqual(dock.getpixel((x,39*k))[3],255)
                self.assertEqual(dock.getpixel((x,70*k))[3]>200,j in (0,2,7))
            bg=Image.new('RGB',(640*k,100*k))
            place_dock(bg,dock,k,0)
            self.assertIsNone(bg.getbbox())
            place_dock(bg,dock,k,1)
            self.assertIsNotNone(bg.getbbox())

    def test_acceleration_and_settle(self):
        from showflow.mission import motion
        for fps in (30,60):
            spread=[motion(n/fps)[0] for n in range(round(1.4*fps)+1)]
            self.assertEqual(spread[0],0)
            self.assertEqual(spread[-1],0)
            self.assertEqual(max(spread),1)
            self.assertLess(spread[1],.04)
            self.assertLess(spread[-2],.04)
            self.assertAlmostEqual(sum(abs(a-b) for a,b in zip(spread,spread[1:])),2)
            for n in range(len(spread)):
                if motion(n/fps)[2]:
                    self.assertEqual(spread[n],1)

    def test_pointer_lands_before_expansion(self):
        from showflow.mission import overview,pointer
        for k in (1,2):
            for px,py in [(350,200),(1500,230),(760,795),(1100,810)]:
                end=(px*k,py*k)
                chosen,other=overview(k,end)
                self.assertGreater(abs(chosen[0]-other[0]),chosen[2])
                for t in (.8,1.09,1.23,1.4):
                    self.assertEqual(pointer(t,(900*k,400*k),end,chosen,k),end)

    def test_switch_boundaries(self):
        steps=[dict(surface=name) for name in ('editor','terminal','app','app','editor')]
        for mode in ('mission-control','fade','cut'):
            for i,step in enumerate(steps):
                configure(step,steps,i,mode)
            for prefix,enabled in [('fade',mode=='fade'),('switch',mode=='mission-control')]:
                self.assertEqual([i for i,s in enumerate(steps) if s[prefix+'_in']],[2,4] if enabled else [])
                self.assertEqual([i for i,s in enumerate(steps) if s[prefix+'_out']],[1,3] if enabled else [])

    def test_round_trip_and_same_app_windows(self):
        from showflow.lab_session import Workspace
        steps = [dict(surface='browser',url='https://docs.python.org/'),
                 dict(surface='browser',url='https://docs.streamlit.io/'),
                 dict(surface='terminal',terminal_mode='standalone'),
                 dict(surface='editor'),dict(surface='terminal',terminal_mode='integrated'),
                 dict(surface='browser',url='https://docs.python.org/')]
        edits = []
        ids = {}
        for i,step in enumerate(steps):
            key = Workspace.window_key(step)
            edit = dict(surface=step['surface'],window_id=ids.setdefault(key,len(ids)))
            configure(edit,steps,i,key=Workspace.window_key)
            edits.append(edit)
        self.assertEqual([e['window_id'] for e in edits],[0,1,2,3,3,0])
        expected = [False,True,True,True,False,True]
        self.assertEqual([e['switch_in'] for e in edits],expected)
        for i,edit in enumerate(edits):
            configure(edit,edits,i)
        self.assertEqual([e['switch_in'] for e in edits],expected)
        self.assertEqual([e['switch_out'] for e in edits],expected[1:]+[False])

    def test_toolbar_and_cursor(self):
        def encode(size,color):
            b=BytesIO()
            Image.new('RGB',size,color).save(b,'PNG')
            return b.getvalue()
        result,point=endpoint((encode((1920,992),'#2b2b2b'),encode((1920,88),'red'),(50,120,'arrow'),None,0),1)
        self.assertEqual(point,(50,208))
        self.assertEqual(result.getpixel((0,87)),(255,0,0))
        self.assertEqual(result.getpixel((0,88)),(31,31,31))

    @patch('showflow.mission.animate',return_value=84)
    def test_multiple_switches(self,render):
        cap=SimpleNamespace(root=Path('.'),lengths={1:10,2:20,3:10},switches={},
            endpoints={(1,'out'),(2,'in'),(2,'out'),(3,'in')},trace=[(9,1),(10,2),(30,3)])
        self.assertEqual(insert(cap,[1,2,3]),[1,Path('switch2.mp4'),2,Path('switch3.mp4'),3])
        self.assertEqual(cap.trace,[(9,1),(94,2),(198,3)])
