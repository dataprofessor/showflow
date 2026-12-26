"""Browser window boundaries, independent state and the rendered transition clock."""
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from showflow import Agent, Recorder


class BrowserWindows(TestCase):
    def test_tour(self):
        agent = Agent()
        for goal, names in [
            ("Switch from Streamlit to a Jupyter notebook and back", ["app","jupyter","app"]),
            ("Show Colab then Streamlit", ["colab","app"]),
        ]:
            steps = agent.plan(goal)["outline"][1:]
            self.assertEqual([s["window"] for s in steps],names)
            self.assertNotIn("transition",steps[0])
            self.assertTrue(all(s["transition"]=="mission-control" for s in steps[1:]))
        self.assertIn("terminal",[s["surface"] for s in agent.plan(
            "Build a Streamlit app from a notebook")["outline"]])

    def test_round_trip(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"index.html").write_text("<h1>Session</h1><input>")
            server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=tmp))
            self.addCleanup(server.server_close)
            Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.shutdown)
            url=f"http://127.0.0.1:{server.server_port}/"
            with Recorder(root/"round",resolution="1080p",fps=30) as rec:
                rec.open(url,window="app",hold=.3)
                first=rec.page
                first.locator("input").fill("preserve me")
                with self.assertRaises(ValueError):
                    rec.switch_window("unknown")
                rec.open(url,window="colab",hold=.3)
                self.assertIsNot(first.context,rec.page.context)
                with self.assertRaisesRegex(ValueError,"target window"):
                    rec.click(first.locator("input"))
                self.assertEqual(rec.page.locator("input").input_value(),"")
                rec.open(url+"index.html",hold=.3)
                rec.switch_window("app",hold=.3)
                self.assertIs(first,rec.page)
                self.assertEqual(first.locator("input").input_value(),"preserve me")
            edits=json.loads((rec.project.root/"timeline.json").read_text())
            self.assertEqual([e["window_title"] for e in edits],
                             ["Streamlit","Google Colab","Google Colab","Streamlit"])
            self.assertTrue(all(url not in str(e) for e in edits))
            result=rec.export(root/"tour.mp4",quality="draft")
            self.assertEqual(result["switches"],{2:42,4:42})
            cut=rec.export(root/"cut.mp4",quality="draft",app_transition="cut")
            self.assertEqual(cut["switches"],{})
            self.assertEqual(result["frames"]-cut["frames"],84)

    def test_stable_positions(self):
        from showflow.mission import window_positions, pointer
        app=dict(surface="app",window_id=2)
        notebook=dict(surface="notebook",window_id=3)
        for k in [1,2]:
            end=(310*k,250*k)
            book_slot,app_slot=window_positions(app,notebook,k,end)
            self.assertEqual(window_positions(notebook,app,k,end),(app_slot,book_slot))
            self.assertLess(app_slot[0],book_slot[0])
            x,y=pointer(.95,end,end,book_slot,k)
            self.assertTrue(book_slot[0]<x<book_slot[0]+book_slot[2])
            self.assertTrue(book_slot[1]<y<book_slot[1]+book_slot[3])
            self.assertEqual(pointer(1.4,end,end,book_slot,k),end)
