import json
import os
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from showflow import Browser, Recorder
from tests.test_mac_preview import frame, near

class MacSurfaces(unittest.TestCase):
    def test_bad_interiors(self):
        for value in ('#ff', 'white', 'red,blue', '#00000000'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Recorder(environment='macos',terminal_background=value)

    def test_environment_default(self):
        rec = Recorder(environment="macos",background="auto")
        self.assertNotIn("background", rec.plan)
        self.assertEqual(rec.plan["cursor_style"], "mac")

    @unittest.skipUnless(os.environ.get('SHOWFLOW_TERMINAL_TEST')=='1','Needs native terminal')
    def test_image_wallpaper_and_bash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            wall = root / 'tiny portrait.png'
            Image.new('RGB',(18,32),'#046655').save(wall)
            with Recorder(environment='macos', project=root/'image',background_image=wall) as rec:
                rec.open_terminal(shell='bash')
                self.assertEqual(rec.run('echo $0').stdout.split('/')[-1], 'bash')
            still = frame(rec.export(root/'image.mp4'),.5)
            self.assertTrue(near(still,(20,12),(4,102,85)))
            self.assertTrue(near(still,(1600,660),(30,30,30)))

    def test_safari_form(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with Recorder(authenticity="fixture", environment='macos',browser=Browser(name='safari',theme='light'),
                          project=root/'browser',resolution='1080p',fps=30,
                          background='#3A8EEE,#8B5CF6',browser_padding='5%') as rec:
                rec.page.set_content("""<style>body{margin:14% 25%;font:26px sans-serif;background:#f4f6fd}input,button{padding:16px;font-size:26px;border-radius:12px}button{background:#573de6;color:white;border:0;cursor:pointer}</style>
                <title>Welcome</title><h1>Try Showflow</h1>
                <input aria-label="Name" placeholder="Your name"><button onclick="document.querySelector('h1').textContent='Hello, '+document.querySelector('input').value">Continue</button>""")
                rec.fill(rec.page.get_by_label('Name'),'Taylor')
                rec.click('Continue')
                self.assertEqual(rec.page.locator('h1').inner_text(),'Hello, Taylor')
            rec.export(root/'safari.mp4')
            states = json.loads((root/'safari.cursor.json').read_text())
            self.assertTrue({'hand','text','arrow'} <= {row[-1] for row in states})
            still = frame(root/'safari.mp4',.4)
            self.assertEqual(still.size,(1920,1080))
            self.assertTrue(near(still,(20,5),(58,142,238)))
            self.assertTrue(near(still,(20,1075),(139,92,246)))
