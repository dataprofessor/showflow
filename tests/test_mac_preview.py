"""Integration checks for the simulated macOS environment. Runs on Linux."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from io import BytesIO

from PIL import Image
from showflow import Recorder, Browser, Cursor

def frame(path, seconds):
    data = subprocess.check_output(['ffmpeg','-v','error','-ss',str(seconds),'-i',str(path),
                                    '-frames:v','1','-f','image2pipe','-c:v','png','-'])
    return Image.open(BytesIO(data)).convert('RGB')

def near(image, xy, expected):
    return max(abs(a-b) for a,b in zip(image.getpixel(xy),expected)) < 7

@unittest.skipUnless(os.getenv('SHOWFLOW_TERMINAL_TEST')=='1','Needs X11 and VTE')
class MacRecording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        with Recorder(environment='macos',project=root/'mac',fps=30,
                      background='#3A8EEE,#8B5CF6',terminal_background='#1E1E1E',terminal_transparency=.30) as rec:
            rec.open_terminal()
            cls.results = [rec.run(command, check=False) for command in [
                'echo $ZSH_VERSION', 'stty size', 'echo "Hello from Showflow"',
                "printf '%0110d\\n' 7", "seq 26", "false", 'echo ready']]
            try:
                rec.run('sleep 5', timeout=.3)
            except TimeoutError:
                cls.recovered = rec.run('echo recovered').stdout
        cls.recorder = rec
        cls.movie = rec.export(root/'terminal.mp4')
        if os.getenv('MAC_DEMO'):
            rec.export(Path(os.environ['MAC_DEMO'])/'terminal.mp4')
        cls.first = frame(cls.movie,.35)

    def test_shell(self):
        self.assertRegex(self.results[0].stdout,r'^\d+\.\d+')
    def test_dimensions(self):
        self.assertEqual(self.results[1].stdout,'24 110')
    def test_english_text(self):
        self.assertEqual(self.results[2].stdout,'Hello from Showflow')
    def test_last_column(self):
        self.assertEqual(self.results[3].stdout,'0'*109+'7')
    def test_scrollback(self):
        self.assertEqual(self.results[4].stdout.splitlines(),list(map(str,range(1,27))))
    def test_failure(self):
        self.assertEqual(self.results[5].returncode,1)
        self.assertEqual(self.results[6].stdout,'ready')
    def test_timeout(self):
        self.assertEqual(self.recovered,'recovered')
    def test_frame_rate(self):
        rate = subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=r_frame_rate','-of','csv=p=0',self.movie])
        self.assertEqual(rate.strip(),b'30/1')
    def test_controls(self):
        for x,rgb in zip([110,145,180],[(255,95,87),(254,188,46),(40,200,64)]):
            self.assertTrue(near(self.first,(x,82),rgb))
    def test_gradient(self):
        self.assertTrue(near(self.first,(20,5),(58,142,238)))
        self.assertTrue(near(self.first,(20,1075),(139,92,246)))
    def test_interior(self):
        for y in (200,700,890):
            wall = self.first.getpixel((12,y))
            blend = tuple(round(.7*30+.3*c) for c in wall)
            self.assertTrue(near(self.first,(1200,y),blend), (y, self.first.getpixel((1200,y)),blend))
            self.assertTrue(near(self.first,(95,y),blend))

    def test_window_shadow(self):
        gray = self.first.convert('L')
        for y in (150,500,935):
            self.assertLess(gray.getpixel((1970,y)),gray.getpixel((2000,y))-7)
        # Downward offset makes the lower edge darker than the upper one.
        def drop(y):
            return gray.getpixel((20,y))-gray.getpixel((1024,y))
        self.assertGreater(drop(980),drop(49)+5)

    def test_no_spill(self):
        for y in (150,500,935):
            self.assertTrue(near(self.first,(2010,y),self.first.getpixel((2000,y))))

    def test_light_text_on_dark_terminal(self):
        self.assertGreater(self.first.crop((100,115,360,150)).convert('L').getextrema()[1],200)

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            self.recorder.export(self.movie)

class TerminalTransparency(unittest.TestCase):
    def test_default_and_limits(self):
        self.assertEqual(Recorder().terminal_transparency, 0)
        for value in (0, .3, 1):
            self.assertEqual(Recorder(terminal_transparency=value).terminal_transparency, value)

    def test_invalid_transparency(self):
        for value in (-.01, 1.01, True, None, "30%", float("nan")):
            with self.assertRaisesRegex(ValueError, "terminal_transparency"):
                Recorder(terminal_transparency=value)
