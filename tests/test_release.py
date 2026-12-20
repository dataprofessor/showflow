import os
import subprocess
import tempfile
import unittest
from array import array
from pathlib import Path
from unittest.mock import Mock, patch

from showflow import browser_runtime
from showflow import narration
from showflow import Browser, Camera, Recorder


class ReleaseTests(unittest.TestCase):
    @patch.dict(os.environ, SHOWFLOW_CHROMIUM="auto")
    @patch("showflow.browser_runtime.shutil.which", return_value=None)
    def test_probe_before_fallback(self, _):
        pw = Mock()
        shell, full = Mock(), Mock()
        pw.chromium.executable_path = "/full"
        pw.chromium.launch.side_effect = [shell, full]
        shell.new_page.return_value.screenshot.side_effect = TimeoutError("stalled")
        browser, detail = browser_runtime.launch_checked(pw)
        self.assertIs(browser, full)
        shell.close.assert_called_once()
        self.assertIn("/full", detail)
        self.assertIn("stalled", detail)
        full.new_page.return_value.close.assert_called_once()

    @patch.dict(os.environ, SHOWFLOW_CHROMIUM="full")
    def test_explicit_browser_does_not_switch(self):
        pw = Mock()
        pw.chromium.launch.side_effect = RuntimeError("failed")
        with self.assertRaisesRegex(RuntimeError, "full: failed"):
            browser_runtime.launch_checked(pw)
        self.assertEqual(pw.chromium.launch.call_count, 1)

    def test_trim_only_static_pause(self):
        edit = dict(action="scroll", geometry=dict(auto_hold=4))
        frames = list(range(30)) + [30]*120
        for mode in ("reading", "original", "adaptive"):
            self.assertEqual(narration.trim_pause(frames, [], edit, 30, mode, False), 0)
        self.assertEqual(narration.trim_pause(frames, [], dict(edit,hold=2), 30, "compact", True), 0)
        self.assertGreater(narration.trim_pause(frames, [(60,"bar")], edit, 30, "adaptive", True), 0)
        self.assertEqual(len(frames), 60+round(.85*30))
        self.assertEqual(frames[:30], list(range(30)))

    def test_visible_keys_and_aac(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with Recorder(root/"typing", authenticity="fixture", resolution="1080p", fps=30,
                          browser=Browser(name="none"), camera=Camera(mode="off")) as rec:
                rec.page.set_content('<input id="input" style="position:absolute;left:200px;top:200px;'
                                     'font:100px monospace;border:none;outline:none;caret-color:transparent">')
                rec.type("#input", "MMM", delay_ms=200, hold=.4)
            out = root/"type.mp4"
            rec.export(out, cursor="none")
            cmd = ["ffmpeg","-v","error","-i",str(out)]
            pixels = subprocess.check_output(cmd + ["-vf","crop=180:120:200:200,scale=90:60,format=gray","-f","rawvideo","-"])
            samples = array("h", subprocess.check_output(cmd+["-ac","1","-ar","24000","-f","s16le","-"]))
            # Find the three glyphs independently from the rendered AAC transients.
            for col in range(3):
                first = next(i for i in range(len(pixels)//5400)
                             if sum(pixels[5400*i+y*90+x] < 100 for y in range(60)
                                    for x in range(col*30+4, col*30+25)) > 100)
                if not col:
                    onset = next(i for i,v in enumerate(samples) if abs(v)>500)
                peak = next(i for i in range(max(0,onset+4800*col-480),len(samples)) if abs(samples[i])>500)
                self.assertAlmostEqual(first/30, peak/24000, delta=1/30)

    def test_direct_small_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with Recorder(root/"large", authenticity="fixture", resolution="4k",fps=30,captions=True) as rec:
                rec.page.set_content('<h1>demo</h1><a href="#">API reference</a><h2>API reference</h2>')
                with self.assertRaisesRegex(ValueError, "unique Playwright locator"):
                    rec.click("API reference")
                rec.show("demo",caption="Use `st.slider`",lead=.2,hold=.5)
            from showflow.pipeline import Pipeline
            render=Pipeline.render
            for size, width in (("1080p",1920), ("720p",1280)):
                target=root/(size+".mp4")
                with patch.object(Pipeline, "render", autospec=True, side_effect=render) as call:
                    rec.export(target,resolution=size)
                self.assertEqual(call.call_args.args[1], target)
                actual=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                    "-show_entries","stream=width","-of","csv=p=0",str(target)])
                self.assertEqual(int(actual),width)
