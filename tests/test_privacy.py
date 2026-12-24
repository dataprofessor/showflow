"""Isolated regression fixtures. Never use these pages or clips as demos."""
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright

import showflow as sf
from showflow.privacy import scrub


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_sensitive_narration(self):
        from showflow.narration import prepare
        manifest = self.root / "narration.json"
        manifest.write_text(json.dumps({"1": {"text": "TOKEN=testing123"}}))
        with self.assertRaisesRegex(ValueError, "possible credentials"):
            prepare(manifest, [{"scene": 1}], 1, self.root, tts="elevenlabs", dry_run=True)

    def test_patterns(self):
        for value in ("Basic dXNlcjpwYXNz", "TOKEN=testing123", "api_key: example", "Bearer placeholder",
                      "sk-proj-EXAMPLE123456789", "https://user:example@localhost"):
            self.assertEqual(scrub(value), "[redacted]")
        self.assertEqual(scrub("basic concepts and basic understanding"), "basic concepts and basic understanding")
        self.assertEqual(scrub("API reference"), "API reference")
        with self.assertRaises(ValueError):
            sf.Privacy(selectors="#personal")

    def test_capture(self):
        sample = "API_KEY=EXAMPLE123456789"
        path = self.root / "test"
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = b.new_page()
            page.set_content(f"""<title>{sample}</title>
              <style>body{{margin:0}}div,input{{display:block;font:32px monospace;
                 width:650px;height:70px;box-sizing:border-box;background:white}}</style>
              <div>{sample}</div><input aria-label="Token" value="placeholder">
              <div id="personal">Confidential</div><div>Visible information</div>""")
            with sf.Recorder(path, page=page, resolution="1080p", fps=30,
                             authenticity="fixture", privacy=sf.Privacy(selectors=("#personal",)),
                             browser=sf.Browser(name="none")) as rec:
                rec.show("body", overview=True, caption=sample, narration=sample, hold=.2)
                self.assertEqual(page.locator("[data-showflow-private]").count(), 3)
                page.evaluate("document.body.lastChild.textContent='password: changeme'")
                self.assertEqual(page.locator("[data-showflow-private]").count(), 4)
            self.assertFalse(page.locator("[data-showflow-private]").count())
            b.close()
        root = rec.project.root
        for doc in root.glob("*.json"):
            self.assertNotIn(sample, doc.read_text())
        for frame in (root/"capture").glob("*.jpg"):
            with Image.open(frame) as im:
                for y in (0, 70, 140):
                    band = im.crop((12,y+10,475,y+60)).convert("L")
                    self.assertLess(ImageStat.Stat(band).stddev[0], 2)
                self.assertGreater(ImageStat.Stat(im.crop((10,220,390,270))).stddev[0], 15)
        with self.assertRaises(ValueError):
            rec.project.replace_scene(1, rec.project, output=self.root/"invalid")

    def test_manual_video(self):
        source = self.root/"source.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=10",
                        "-t","0.4","-c:v","libx264",str(source)],check=True)
        original = source.read_bytes()
        for mode in ("mask","blur"):
            dest = self.root/(mode+".mp4")
            sf.redact_video(source,dest,regions=[(40,40,120,50)],mode=mode,auto=False)
            self.assertTrue(dest.stat().st_size)
            with self.assertRaises(FileExistsError):
                sf.redact_video(source,dest)
        self.assertEqual(original, source.read_bytes())
        with self.assertRaises(ValueError):
            sf.redact_video(source,self.root/"bad.mp4",regions=[(1,1,350,2)],auto=False)

    @unittest.skipUnless(shutil.which("tesseract"), "optional local OCR")
    def test_ocr(self):
        from PIL import ImageDraw, ImageFont
        image = Image.new("RGB", (1000,300), "white")
        font = ImageFont.truetype(str(Path(sf.__file__).parent/"fonts/DejaVuSansMono-Bold.ttf"),40)
        ImageDraw.Draw(image).text((60,100),"API_KEY=EXAMPLE123456789",fill="black",font=font)
        src = self.root/"test.mp4"
        dest = self.root/"safe.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","rawvideo","-s","1000x300","-pix_fmt","rgb24",
                        "-i","-","-c:v","libx264",str(src)],input=image.tobytes(),check=True)
        report = sf.redact_video(src,dest)
        self.assertNotIn("EXAMPLE",json.dumps(report))
        raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(dest),"-frames:v","1",
                                       "-f","image2pipe","-vcodec","png","-"])
        with Image.open(BytesIO(raw)) as im:
            self.assertLess(im.convert("L").crop((63,113,620,136)).getextrema()[1], 10)
            self.assertGreater(im.getpixel((20,20))[0], 245)

    @unittest.skipUnless(shutil.which("tesseract"), "optional local OCR")
    def test_changed_lines_and_duplicate_frames(self):
        from PIL import ImageDraw, ImageFont
        font = ImageFont.truetype(str(Path(sf.__file__).parent/"fonts/DejaVuSansMono-Bold.ttf"), 40)
        frame = Image.new("RGB", (1000, 720), "white")
        initial = frame.tobytes()
        ImageDraw.Draw(frame).text((60, 510), "API_KEY=EXAMPLE123456789", font=font, fill="black")
        src = self.root/"incremental.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-s", "1000x720",
                        "-pix_fmt", "rgb24", "-r", "1", "-i", "-", "-c:v", "ffv1", str(src)],
                       input=initial*2 + frame.tobytes()*2, check=True)
        report = sf.redact_video(src, self.root/"safe.mp4", incremental=True)
        self.assertEqual(report["samples"], 4)
        self.assertEqual(report["ocr_scans"], 2)
        self.assertLess(report["ocr_pixels"], 2*1000*720)
        self.assertTrue(any(y < 535 < y+h for _,y,_,h in report["regions"]))
