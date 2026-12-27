from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
import unittest

from PIL import Image

from showflow.capture import Capture
from showflow.layout import Layout
from showflow.pipeline import Pipeline
from showflow.toolbar import Toolbar


class WindowTests(unittest.TestCase):
    def test_dimensions(self):
        self.assertEqual(Layout.from_plan({}).geometry(1),(0,0,1920,1080))
        for scale in (1,2):
            for pad in ('10%',108,'108'):
                plan=dict(browser_padding=pad,caption_position='above')
                x,y,w,h=Layout.from_plan(plan).geometry(scale)
                self.assertEqual((x,y),(192*scale,108*scale))
                self.assertEqual((2*x+w,2*y+h),(1920*scale,1080*scale))
        self.assertEqual(Layout.from_plan(dict(caption_position='below')).browser_padding,64)
        self.assertEqual(Layout.from_plan(dict(caption_position='above',browser_padding=8)).browser_padding,60)
        self.assertEqual(Layout.from_plan(dict(caption_position='above',browser_padding='6%')).geometry(1),
                         (114,64,1692,952))
        for bad in [dict(browser_padding=-10),dict(background='unknown'),dict(caption_position='left')]:
            with self.assertRaises(ValueError):
                Layout.from_plan(bad)

    def test_bottom_overlay(self):
        from showflow import captions
        layout=Layout.from_plan(dict(browser_padding='6%'))
        buf=BytesIO()
        Image.new('RGB',(320,180),'white').save(buf,'JPEG')
        for k in (1,2):
            png=captions.subtitle(1,2,'Bottom caption',k,[buf.getvalue()],layout=layout)
            with Image.open(BytesIO(png)) as image:
                self.assertEqual(image.height,48*k)
            with tempfile.TemporaryDirectory() as d:
                filters=captions.overlay([], '', Path(d), 1, png, k, layout=layout,
                                         align='bottom-center')
                self.assertIn(f'x=(W-w)/2:y=H-h-{(64+28)*k}',filters.replace("'",""))

    def test_outside_caption(self):
        for side,position in [('left','above'),('right','below')]:
            with self.subTest(position=position),tempfile.TemporaryDirectory() as d:
                plan=dict(steps=[{}],captions=True,caption_position=position,caption_align=side,
                          browser_frame='none',background='#000000',encoder='cpu')
                cap=Pipeline(d,1,30,plan,False) if position=='above' else Capture(d)
                cap.toolbar=Toolbar(cap,plan)
                buf=BytesIO()
                Image.new('RGB',(1920,1080),'white').save(buf,'JPEG')
                cap.hold(cap.add(buf.getvalue()),.3)
                cap.chapters.append((0,.3,'Run `pip install streamlit`.'))
                out=Path(d)/'test.mp4'
                if isinstance(cap,Pipeline):
                    cap.submit()
                cap.close()
                try:
                    cap.render(out)
                finally:
                    if isinstance(cap,Pipeline):
                        cap.abort()
                frame=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-frames:v','1',
                   '-pix_fmt','gray','-f','rawvideo','-'])
                image=Image.frombytes('L',(1920,1080),frame)
                self.assertGreater(image.crop((135,68,1785,1012)).getextrema()[0],235)
                self.assertLess(image.getpixel((100,540)),10)
                self.assertLess(image.getpixel((1820,540)),10)
                # The 48px capsule leaves 8px clear on both sides of the caption.
                for y in (4,60,1020,1076):
                    self.assertLess(image.crop((0,y,1920,y+1)).getextrema()[1],15)
                above=image.getpixel((120,32))
                below=image.getpixel((1794,1048))
                # 58% opaque white on black, allowing for video compression.
                self.assertAlmostEqual(above,round(255*.58) if position=='above' else 0,delta=8)
                self.assertAlmostEqual(below,round(255*.58) if position=='below' else 0,delta=8)
