import json
import shutil
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from playwright.sync_api import sync_playwright

from showflow import Caption, Recorder, Project, captions
from showflow.caption_content import plain
from showflow.lower_third import Sequence, Design
from showflow.planning import validate_plan
from showflow.preferences import apply_preset
from showflow.targets import placement


class LowerThirdTests(unittest.TestCase):
    def test_content_and_defaults(self):
        self.assertEqual(Caption().style, 'compact')
        self.assertEqual(Caption().options()['caption_transparency'], .42)
        self.assertEqual(plain('Hello'), 'Hello')
        self.assertEqual(plain({'heading':'Open','text':'The file'}), 'Open — The file')
        self.assertEqual(plain({'text':'Body'}), 'Body')
        self.assertEqual(plain({'heading':'Title'}), 'Title')
        for bad in ({}, {'title':'Bad'}, {'text':5}, 'two\nlines', None):
            with self.assertRaises(ValueError):
                plain(bad)
        settings=Caption(enabled=True,style='lower-third',opacity='83%',blur=0).options()
        self.assertAlmostEqual(settings['caption_transparency'],.17)
        self.assertEqual(settings['caption_blur'],0)
        cap=SimpleNamespace()
        captions.configure(cap,apply_preset(dict(preset='dataprofessor',caption_style='lower-third')))
        self.assertEqual(cap.caption_transparency,.42)
        self.assertEqual(cap.caption_align,'bottom-left')

    def test_invalid_options(self):
        for option in (dict(progress='dots'),dict(width=-1),dict(padding=0),dict(radius=-4),
                       dict(text_align='top'),dict(show_step=1),dict(accent='no'),dict(shadow=2)):
            with self.assertRaises(ValueError):
                Caption(style='lower-third',**option).options()
        with self.assertRaises(ValueError):
            Sequence(Design(width=200), [], 'inter')

    def test_measured_box_and_centering(self):
        values=[{'heading':'Typography','text':'Keep the full value for the notebook check.'},
                {'heading':'Applying changes'}, {'text':'Check glyphs like gjpqy.'},
                'A longer description with `some_code(x)` and a verylongword'*2]
        steps=[dict(caption=v) for v in values]
        for scale in (1,2):
            for progress in ('segments','bar','none'):
                seq=Sequence(Design(width='45%',progress=progress,show_step=False),steps,'inter')
                self.assertEqual(seq.width,864)
                for i,value in enumerate(values,1):
                    card=seq.render(i,len(values),value,scale,'inter',230,.83,1)
                    with Image.open(BytesIO(card.text)) as img:
                        self.assertEqual(img.size,((864+40)*scale,(seq.height+40)*scale))
                        left,top,right,bottom=img.getbbox()
                        self.assertLessEqual(abs(top-(img.height-bottom)),4*scale)
                        self.assertGreaterEqual(left,(seq.rail+42)*scale)
                        self.assertLessEqual(right,img.width-40*scale)
                    self.assertEqual(card.enter,i==1)
                    self.assertEqual(card.leave,i==len(values))

    def test_continuity_and_placement(self):
        plan=dict(url='https://docs.python.org/3/',caption_style='lower-third',
                  steps=[dict(action='show',target='h1',caption={'heading':'First'})])
        validate_plan(plan)
        seq=Sequence(Design(),plan['steps']+[{},dict(caption='Next')],'inter')
        self.assertTrue(seq.render(3,3,'Next',1,'inter',10,.83,1).enter)
        edit=dict(geometry=dict(action='show',event=.2,box=[.5,.84,.01,.01]))
        self.assertEqual(placement('auto',edit,None,30),'center')
        self.assertEqual(placement('auto',edit,None,30,height=.18),'top-center')

    def test_save_and_offline_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            style=Caption(enabled=True,style='lower-third',progress='bar',rise=True)
            title={'heading':'Read the page','text':'Check the title.'}
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
                page=browser.new_page()
                page.set_content('<h1>Page title</h1>')
                with Recorder(root/'capture',page=page,resolution='1080p',fps=30,
                              authenticity='fixture',captions=style) as rec:
                    with rec.scene(caption=title,hold=.4):
                        pass
                    rec.show('Page title',caption={'heading':'Done'},hold=.4)
                browser.close()
            project=Project.load(root/'capture')
            timeline=json.loads((project.root/'timeline.json').read_text())
            self.assertEqual(timeline[0]['caption'],title)
            saved=project.export(root/'saved.mp4',quality='draft')
            self.assertEqual(saved['caption_style'],'lower-third')
            self.assertEqual(saved['caption_design']['progress'],'bar')
            other=project.export(root/'compact.mp4',quality='draft',captions=Caption(enabled=True))
            self.assertEqual(other['caption_style'],'compact')
            self.assertEqual(other['cache_hits'],0)
            self.assertEqual(saved['frames'],other['frames'])
            self.assertTrue(style.apply(root/'saved.mp4',root/'timed.mp4',[
                dict(start=0,caption='Start'),dict(start=.4,caption=title)],resolution='720p').exists())
            with self.assertRaises(ValueError):
                style.apply(root/'saved.mp4',root/'bad.mp4',[dict(start=-1,caption='Invalid')])
