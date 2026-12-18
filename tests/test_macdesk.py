import unittest
from PIL import Image
from showflow.gestures import cadence
from showflow.camera import tracking_edit,plan_shots,view
from showflow.review import frame_issue
from showflow.macdesk import menu


class DesktopPresentation(unittest.TestCase):
    def test_menu(self):
        code=menu('Code',2,'Wed 09:41')
        self.assertEqual(code.size,(3840,72))
        self.assertNotEqual(code.tobytes(),menu('Chrome',2,'Wed 09:41').tobytes())

    def test_legacy_timestamp_and_status_area(self):
        code=menu('Code',1,'Wed Dec 16   04:36')
        chrome=menu('Chrome',1,'Wed 16 Dec  04:36')
        self.assertEqual(code.crop((1200,0,1920,36)).tobytes(),chrome.crop((1200,0,1920,36)).tobytes())
        self.assertEqual(code.crop((900,0,1100,36)).getchannel('A').getextrema(),(125,125))

    def test_typing(self):
        def times(speed):
            return list(cadence('streamlit run app.py',speed,17))
        self.assertEqual(times(135),times(135))
        self.assertGreater(times(135)[9],times(135)[8])
        self.assertAlmostEqual(sum(times(120))*2,sum(times(60)))

    def test_switch_resets_zoom(self):
        edit=tracking_edit(dict(geometry=dict(action='hover',role='content',tooltip='242',
            box=[.55,.2,.05,.2])),[],60,dict(width=3840,height=1896))
        self.assertGreater(edit['camera'],1)
        shots=plan_shots([dict(edit,switch_out=True),dict(edit,switch_in=True)],[180,180],60)
        self.assertEqual(view(shots[1],179)[0],1)
        self.assertEqual(view(shots[2],0)[0],1)

    def test_blackout_and_abrupt_brightness(self):
        black=Image.new('L',(128,72),0)
        dark=Image.new('L',(128,72),27)
        white=Image.new('L',(128,72),250)
        self.assertIsNone(frame_issue(dark,dark))
        self.assertEqual(frame_issue(black,dark),'Black frame')
        self.assertEqual(frame_issue(white,dark),'Abrupt visual change')

    def test_translucent_ink(self):
        from io import BytesIO
        from showflow.captions import subtitle
        sample=BytesIO()
        Image.new('RGB',(320,180),'black').save(sample,'PNG')
        for text in ('Readable text','`streamlit run`'):
            image=Image.open(BytesIO(subtitle(1,3,text,1,[sample.getvalue()],.45,text_transparency=.12)))
            ink=image.crop((140,10,image.width-15,image.height-10)).getchannel('A')
            self.assertEqual(ink.getextrema(),(140,224))
            self.assertEqual(image.getpixel((17,32))[3],255)

    def test_approach(self):
        from showflow.record import trajectory
        quick=list(trajectory(0,0,800,0,1,.5,60,approach=.32))
        regular=list(trajectory(0,0,800,0,1,.5,60))
        self.assertEqual(len(quick),len(regular))
        self.assertEqual(quick[-1],(800,0))
        self.assertGreater(quick[30][0],regular[30][0])
        self.assertLess(quick[-1][0]-quick[-2][0],1)
