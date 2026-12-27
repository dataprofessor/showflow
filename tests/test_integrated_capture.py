"""Disposable localhost fixtures for automated tests only."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

import showflow as sf
from showflow.camera import tracking_edit
from showflow.pacing import timing
from showflow.review import frame_issue
from PIL import Image


class Walkthrough(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                     partial(SimpleHTTPRequestHandler, directory=folder.name))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_port}/"
        (self.root / "index.html").write_text('<h1>Start</h1><a href="/page.html">Read</a>')
        (self.root / "page.html").write_text("""
            <h1>Chapter</h1>
            <main style="height:400px;overflow-y:auto;width:600px">
            <p>Read this chapter</p><div style="height:800px"></div>
            <pre>print(42)</pre></main>
            <input type="password" value="PRIVATE_TEST_VALUE">""")

    def test_visible_return_to_auto_page_zoom(self):
        (self.root/"index.html").write_text('<main style="width:500px;margin:auto"><h1>Visits</h1><svg width="480" height="150"><g class="mark-rect role-mark"></g></svg></main>')
        with sf.Recorder(self.root/"zoom",resolution="1080p",fps=30,
                         browser=sf.Browser(zoom="auto")) as rec:
            rec.open(self.url)
            fit=rec.page._zoom
            self.assertGreater(fit,1)
            rec.show("Visits",zoom=1,hold=.1)
            move=rec.show("Visits",zoom="auto",hold=.1)
            self.assertGreater(move["zoom_frames"],1)
            self.assertEqual(move["zoom"],fit)
            self.assertEqual(rec.show("Visits",zoom="auto",hold=.1)["zoom_frames"],0)

    def test_rehearsal_blocks_obstruction_and_missing_destination_target(self):
        for overlay in (False, True):
            if overlay:
                with (self.root / "index.html").open("a") as f:
                    f.write('<div style="position:fixed;inset:0;background:orange"></div>')
            plan = dict(url=self.url, steps=[
                dict(action="click", target="a", path="/page.html"),
                dict(action="show", target="#missing")])
            result = sf.preflight(plan, follow=True)
            self.assertFalse(result["ready"])
            self.assertEqual(result["targets"], ["blocked", "deferred"] if overlay
                             else ["located", "blocked"])
            self.assertEqual(result["actions_executed"], 0)

    def test_rehearse_capture_and_replace(self):
        output = self.root / "video.mp4"
        with sf.record(output, resolution="1080p", fps=30, preset="minimal",
                       quality="fast", rehearsal=True, pace="adaptive",
                       quality_check=True, diagnostics=True) as rec:
            rec.open(self.url)
            rec.click("Read", path="/page.html")
            rec.scroll_to("css=pre")
        report = rec.report()
        self.assertEqual(report["rehearsal"]["targets"], ["located", "located"])
        self.assertEqual(report["scenes"][-1]["check"], "panel moved")
        self.assertEqual(report["timings"][-1]["reason"], "code")
        self.assertGreater(report["visual"]["frames_checked"], 0)
        self.assertGreaterEqual(report["privacy"]["peak_marked_elements"], 1)
        self.assertNotIn("PRIVATE_TEST_VALUE", json.dumps(report))
        project = sf.Project.load(self.root / "video")
        original = (project.root / "project.json").read_bytes()
        calls = []
        def capture(take):
            calls.append(1)
            take.open(self.url + "page.html")
            take.show("Chapter", caption="Review this chapter")
        import wave
        with wave.open(str(project.root/"intro.wav"),"wb") as wav:
            wav.setparams((1,2,24000,0,"NONE","NONE"))
            wav.writeframes(bytes(2400))
        script={"1":{"file":"intro.wav"},"3":{"text":"Original explanation","offset":.25}}
        (project.root/"narration.json").write_text(json.dumps(script))
        revised = project.rerecord_scene(3, capture, output=self.root / "revised")
        saved=json.loads((revised.root/"narration.json").read_text())
        self.assertEqual(saved['3'],script['3'])
        self.assertEqual((revised.root/saved['1']['file']).read_bytes(),(project.root/'intro.wav').read_bytes())
        silent=project.replace_scene(3,revised,source_scene=2,output=self.root/"silent",preserve_narration=False)
        self.assertNotIn('3',json.loads((silent.root/'narration.json').read_text()))
        self.assertEqual(calls, [1])
        self.assertEqual(original, (project.root / "project.json").read_bytes())
        info = json.loads((revised.root / "project.json").read_text())
        self.assertEqual(info["scenes"][:2], json.loads(original)["scenes"][:2])
        self.assertEqual(info["evidence"]["events"][2]["replacement_source_scene"], 2)
        with self.assertRaises(FileExistsError):
            project.rerecord_scene(3, capture, output=revised.root)
        self.assertEqual(calls, [1])


class Framing(unittest.TestCase):
    def test_visual_and_timing(self):
        self.assertEqual(frame_issue(Image.new("L", (30,30), 255), None), "Blank white frame")
        simple, dense = [timing({"action":"show"}, {"chart_marks":n}, 0, "adaptive")
                         for n in (2,100)]
        self.assertGreater(dense["hold"], simple["hold"])
        self.assertEqual(timing({"action":"show","hold":1}, {"chart_marks":50}, 0,
                                "adaptive")["hold"], 1)

    def test_content_box_and_zoom_budget(self):
        meta = dict(action="click",role="control",box=[.1,.2,.05,.08],
                    content_box=[.1,.1,.6,.6],page_zoom=1.3)
        shot = tracking_edit(dict(geometry=meta), [], 60, dict(width=1920,height=1080))
        self.assertAlmostEqual(shot["focus"][0], .4, places=2)
        self.assertEqual(shot["camera"], 1)
