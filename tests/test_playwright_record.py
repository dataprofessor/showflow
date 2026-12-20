import asyncio
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from playwright.sync_api import sync_playwright
from playwright.async_api import async_playwright
from showflow.playwright_record import record_page, async_record_page

HTML = """<style>body{background:#123456}</style>
<input><button onclick="this.textContent=String(Number(this.textContent)+1);document.body.style.background='green'">0</button>"""


class ExistingPageTests(unittest.TestCase):
    def check_video(self,path):
        data = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))
        video = data['streams'][0]
        self.assertEqual((video['width'],video['height'],video['r_frame_rate']),(640,360,'60/1'))
        self.assertGreater(float(video['duration']),.4)
        rgb=subprocess.check_output(['ffmpeg','-v','error','-sseof','-0.2','-i',str(path),'-frames:v','1',
                                     '-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','-'])
        self.assertGreater(rgb[1],rgb[2])

    def test_sync(self):
        with sync_playwright() as pw,tempfile.TemporaryDirectory() as d:
            b=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=b.new_page(viewport=dict(width=640,height=360))
            page.set_content(HTML)
            path=Path(d)/'sync.mp4'
            with record_page(page,path,authenticity="fixture",show_actions=True) as same:
                self.assertIs(page,same)
                page.locator('input').fill('Hello')
                page.get_by_role('button').click()
                page.wait_for_timeout(220)
            self.assertEqual(page.locator('button').inner_text(),'1')
            self.check_video(path)
            with self.assertRaisesRegex(ValueError,'original'):
                with record_page(page,path,authenticity="fixture"):
                    raise ValueError('original')
            page.locator('button').click()
            b.close()

    def test_async(self):
        async def verify():
            async with async_playwright() as pw:
                b=await pw.chromium.launch(executable_path=shutil.which('chromium'))
                page=await b.new_page(viewport=dict(width=640,height=360))
                await page.set_content(HTML)
                with tempfile.TemporaryDirectory() as d:
                    path=Path(d)/'async.mp4'
                    async with async_record_page(page,path,authenticity="fixture"):
                        await page.get_by_role('button').click()
                    self.assertEqual(await page.locator('button').inner_text(),'1')
                    self.check_video(path)
                await b.close()
        asyncio.run(verify())
