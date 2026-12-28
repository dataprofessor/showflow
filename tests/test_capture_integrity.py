from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from showflow import Cursor, Recorder, export_hyperframes, record_desktop
from showflow._apple_terminal import fit_frame
from showflow.native_windows import new_outputs


class CaptureIntegrity(unittest.TestCase):
    @patch("showflow.backends.host", return_value="macos")
    def test_selection_fails_closed(self, host):
        with tempfile.TemporaryDirectory() as tmp, patch("showflow._apple_terminal._swift") as swift:
            path = Path(tmp) / "scene.mp4"
            for ids in ([], [False], [0], [-4], [5, 5], [2**32], ["42"]):
                with self.assertRaises(ValueError), record_desktop(path, display="main", windows=ids):
                    self.fail()
            swift.assert_not_called()
            wallpaper = Path(tmp) / "back.png"
            Image.new("RGB",(12,8)).save(wallpaper)
            with record_desktop(path, display="main", windows=[1,12], wallpaper=wallpaper):
                path.write_bytes(b"test")
            args = swift.call_args.args
            self.assertEqual(args[0], "--windows")
            self.assertEqual(args[4:], ("1.0", "1", "1,12", "0", str(wallpaper.resolve())))

    def test_no_reencoding_at_native_size(self):
        buf = BytesIO()
        Image.new("RGB",(1920,1080),"green").save(buf,"JPEG")
        self.assertEqual(fit_frame(buf.getvalue(),1), buf.getvalue())

    def test_fresh_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"old").touch()
            for bad in ("../escape", "/absolute", "old", "..", "sub/file", "a\\b"):
                with self.assertRaises(ValueError):
                    new_outputs(root,[bad])
            self.assertEqual(new_outputs(root,["new.mp4"]), [root/"new.mp4"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_clean_master_and_explicit_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            movie = root / "clip.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=size=64x64:rate=30",
                            "-t","1","-c:v","libx264",str(movie)],check=True)
            folder = root/"edit"
            cue = dict(start=.25,end=.75,caption="A < B")
            with self.assertRaises(ValueError):
                export_hyperframes(movie,folder,captions=[cue,cue])
            html = export_hyperframes(movie,folder,captions=[cue],assets=[movie]).read_text()
            self.assertIn("A &lt; B",html)
            self.assertIn("data-no-timeline",html)
            self.assertNotIn("<audio",html)
            self.assertEqual((folder/"master.mp4").read_bytes(),movie.read_bytes())
            self.assertEqual((folder/"sources"/movie.name).read_bytes(),movie.read_bytes())
            self.assertEqual(json.loads((folder/"captions.json").read_text()),[cue])
            self.assertIn("00:00:00,250", (folder/"captions.srt").read_text())
            with self.assertRaises(FileExistsError):
                export_hyperframes(movie,folder)

    @unittest.skipUnless(os.getenv("SHOWFLOW_TEST_MIXED"), "Opt in to Chromium")
    def test_redirect_tab_popup_and_single_pointer(self):
        from playwright.sync_api import sync_playwright
        from showflow.browser_runtime import launch_checked
        from showflow.record import POINTER
        with ExitStack() as stack:
            pw = stack.enter_context(sync_playwright())
            browser, _ = launch_checked(pw)
            stack.callback(browser.close)
            from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
            from threading import Thread

            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.path == "/login":
                        self.send_response(302)
                        self.send_header("location", "/done")
                        self.end_headers()
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(b"""
                      <div id="agent-pointer">overlay</div><div style="height:950px"></div>
                      <button onclick="window.open('/popup')">Open</button>""")

            server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1",0),Handler))
            Thread(target=server.serve_forever,daemon=True).start()
            stack.callback(server.shutdown)
            for density in (1,2):
                page = browser.new_page(device_scale_factor=density,viewport={"width":900,"height":640})
                rec = Recorder(cursor=Cursor(hide_embedded=("#agent-pointer",)))
                rec._install_pointer_guard(page,stack)
                page.goto(f"http://127.0.0.1:{server.server_port}/login")
                self.assertTrue(page.url.endswith("/done"))
                self.assertFalse(page.locator("#agent-pointer").is_visible())
                page.evaluate("document.documentElement.style.zoom=1.25")
                page.evaluate(POINTER,[15,20,density,"mac",False])
                page.evaluate("window.old=window.__tourCursor.host")
                page.evaluate(POINTER,[15,20,density,"mac",True])
                self.assertTrue(page.evaluate("!old.isConnected && getComputedStyle(__tourCursor.host).opacity==='0'"))
                button = page.locator("button")
                button.scroll_into_view_if_needed()
                box = button.bounding_box()
                x,y = [round(box[a] + box[b]/2) for a,b in (("x","width"),("y","height"))]
                with page.expect_popup() as popup:
                    page.mouse.click(x,y)
                self.assertEqual(page.evaluate("[__tourCursor.x,__tourCursor.y]"),[x,y])
                popup.value.wait_for_url("**/popup")
                popup.value.close()
                page.bring_to_front()
                self.assertTrue(page.url.endswith("/done"))

    @unittest.skipUnless(os.getenv("SHOWFLOW_CHROME") and shutil.which("ffmpeg"), "Chrome with H.264 required")
    def test_preload_before_tab_switch(self):
        from playwright.sync_api import sync_playwright
        from showflow import prepare_playback
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            movie = Path(tmp) / "result with spaces.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=size=160x90:rate=30",
                            "-t","1","-c:v","libx264",str(movie)],check=True)
            browser = pw.chromium.launch(executable_path=os.environ["SHOWFLOW_CHROME"])
            page = browser.new_page()
            clip = prepare_playback(page, movie)
            self.assertEqual(page.url, "about:blank")
            self.assertEqual(clip.url, movie.resolve().as_uri())
            self.assertTrue(clip.evaluate("document.querySelector('video').paused"))
            clip.bring_to_front()
            clip.locator("video").evaluate("v => {v.muted=true;return v.play()}")
            clip.wait_for_function("document.querySelector('video').ended",timeout=5000)
            browser.close()

    @unittest.skipUnless(os.getenv("SHOWFLOW_TEST_MIXED"), "Opt in to Chromium")
    def test_agent_overlay_detection_and_restoration(self):
        from playwright.sync_api import sync_playwright
        from showflow.browser_runtime import launch_checked
        from showflow.record import POINTER
        with ExitStack() as stack:
            pw = stack.enter_context(sync_playwright())
            browser, _ = launch_checked(pw)
            stack.callback(browser.close)
            page = browser.new_page()
            page.set_content("""<style>.blue {position:fixed;width:20px;height:20px;
                pointer-events:none;box-shadow:0 0 10px rgb(30,120,255)}</style>
                <div id="agent-cursor" class="blue"></div>
                <div class="blue" id="badge" style="left:20px;top:20px"></div>
                <button class="blue" id="chatgpt-cursor">A</button>
                <div id="other" class="blue"></div>""")
            rec = Recorder()
            rec._install_pointer_guard(page,stack)
            page.evaluate(POINTER,[0,0,1,"mac",True])
            self.assertFalse(page.locator("#agent-cursor").is_visible())
            page.evaluate("""() => addEventListener("pointermove",e=>{
                const s=document.querySelector("#other").style;
                s.left=e.clientX+"px";s.top=e.clientY+"px";
            })""")
            page.mouse.move(20,20)
            self.assertTrue(page.locator("#other").is_visible())
            page.mouse.move(100,140)
            self.assertFalse(page.locator("#other").is_visible())
            self.assertEqual(page.evaluate("[__tourCursor.x,__tourCursor.y,__sfPointerGuard.count]"),[100,140,2])
            self.assertTrue(page.locator("#badge").is_visible())
            self.assertTrue(page.locator("button").is_visible())
            page.evaluate("window.__sfPointerGuard.dispose()")
            self.assertTrue(page.locator("#agent-cursor").is_visible())
            self.assertTrue(page.locator("#other").is_visible())
            self.assertIsNone(Recorder(cursor=Cursor(auto_replace=False))._pointer_script)

    @unittest.skipUnless(os.getenv("SHOWFLOW_TEST_MIXED") and shutil.which("ffmpeg"), "Opt in to Chromium")
    def test_pixel_repair_keeps_audio_and_rejects_static_badge(self):
        from showflow import replace_agent_cursor
        from PIL import ImageDraw, ImageFilter
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, clean, result = [root/n for n in ("input.mp4","input.clean.mp4","fixed.mp4")]
            def encode(target, step):
                frames = []
                for i in range(12):
                    im = Image.new("RGB",(320,180),"#252525")
                    ImageDraw.Draw(im).rectangle((210,50,290,90),"blue")
                    if step is not None:
                        x=50+step*i
                        mask=Image.new("L", im.size)
                        ImageDraw.Draw(mask).ellipse((x-11,59,x+11,81),138)
                        im.paste((20,120,255),(0,0,*im.size),mask.filter(ImageFilter.GaussianBlur(5)))
                        ImageDraw.Draw(im).ellipse((x-6,64,x+6,76),(20,120,255))
                    frames.append(im.tobytes())
                subprocess.run(["ffmpeg","-v","error","-f","rawvideo","-s","320x180","-r","30",
                                "-pix_fmt","rgb24","-i","-","-f","lavfi","-i","sine=frequency=400:duration=0.4",
                                "-c:a","aac","-c:v","libx264","-crf","13","-pix_fmt","yuv420p",str(target)],
                               input=b"".join(frames),check=True)
            encode(src,7)
            encode(clean,None)
            self.assertEqual(replace_agent_cursor(src,result),dict(frames=12,replaced=12))
            def audio(path):
                return subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map","0:a",
                                                "-c","copy","-f","hash","-"])
            self.assertEqual(audio(src),audio(result))
            pixels = subprocess.check_output(["ffmpeg","-v","error","-i",str(result),"-frames:v","1",
                                              "-f","rawvideo","-pix_fmt","rgb24","-"])
            im = Image.frombytes("RGB",(320,180),pixels)
            self.assertGreater(im.getpixel((240,65))[2],200)
            self.assertLess(im.getpixel((46,70))[2],75)
            self.assertGreater(im.crop((47,67,65,95)).convert("L").getextrema()[1],145)
            badge = root/"badge.mp4"
            encode(badge,0)
            with self.assertRaises(ValueError):
                replace_agent_cursor(badge,root/"bad.mp4",clean=clean)
            self.assertFalse((root/"bad.mp4").exists())
