from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock, skipUnless
from tempfile import TemporaryDirectory
import os

from PIL import Image

from showflow import Recorder
from showflow import mission
from showflow.review import observations


class Gallery(TestCase):
    def test_slot_stability_and_no_overlap(self):
        for count in range(3,13):
            slots=mission.slots(range(count),1)
            for i,(x,y,w,h) in slots.items():
                self.assertTrue(x>=0 and x+w<=1920 and y>=95 and y+h<=995)
                for j,(a,b,c,d) in slots.items():
                    if j!=i:
                        self.assertTrue(x+w<=a or a+c<=x or y+h<=b or b+d<=y)

    def test_never_preview_future_or_duplicate_windows(self):
        cap=SimpleNamespace(edits={i:dict(window_id=w) for i,w in enumerate(
            [0,1,2,1,3,0,4],1)},endpoints={(i,"out"):i for i in range(1,7)})
        with mock.patch.object(mission,"endpoint",return_value=(Image.new("RGB",(20,20)),None)) as read:
            self.assertEqual(len(mission.gallery(cap,2,1)[2]),0)
            self.assertEqual(len(mission.gallery(cap,3,1)[2]),1)
            self.assertEqual(len(mission.gallery(cap,6,1)[2]),2)
            self.assertEqual([call.args[0] for call in read.call_args_list],[1,4,3])
            mission.gallery(cap,6,1)
            self.assertEqual(read.call_count,3)

    def test_review_missing_transition_and_voice_overrun(self):
        cap=SimpleNamespace(fps=30,style={"intro":False},camera={},captions=False,positions={1:"bottom",2:"bottom"},
                            lengths={1:30,2:30},voice_ends={2:1.5},switches={},
                            edits={i:dict(window_id=i,app_transition="mission-control") for i in (1,2)})
        notes=observations(cap)[1]["issues"]
        self.assertIn("Transition does not match window identity",notes)
        self.assertIn("Narration continues past the scene",notes)

    def test_isolated_browser_rejects_native(self):
        rec=Recorder(isolated=True)
        rec.active=True
        with self.assertRaises(ValueError):
            rec.open_terminal(window="shell")

    @skipUnless(os.getenv("SHOWFLOW_TEST_MIXED"),"Requires VS Code, VTE and X11")
    def test_real_editor_and_bash(self):
        with TemporaryDirectory() as directory:
            root=Path(directory)
            file=root/"app.py"
            file.touch()
            with Recorder(root/"demo",resolution="1080p") as rec:
                rec.open_editor(file,window="Code")
                rec.append_code('message = "hello"\n')
                rec.append_code('print(message)')
                self.assertEqual([shot["sync"] for shot in rec.writer.shots[-2:]], ["action", "action"])
                rec.save()
                rec.open_terminal(window="shell")
                rec.run("python app.py",expect_output="hello")
                rec.switch_window("Code")
                rec.replace("hello","again")
                rec.save()
                rec.switch_window("shell")
                rec.run("python app.py",expect_output="again")
            self.assertEqual(file.read_text(),"")

    def test_long_typing_clock(self):
        import subprocess
        from showflow.pipeline import frame_clock
        stamps=[3*i+i//10 for i in range(500)]
        expression=frame_clock(stamps)
        result=subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=32x32:r=30",
                               "-vf",f"setpts='{expression}'","-frames:v","500","-fps_mode","passthrough",
                               "-f","framemd5","-"],capture_output=True,text=True,check=True)
        actual=[int(row.split(",")[2]) for row in result.stdout.splitlines() if not row.startswith("#")]
        self.assertEqual(actual,stamps)

    def test_next_move(self):
        from showflow import Teaching
        lesson=Teaching.workshop()
        before=["context","prerequisites","why"]
        self.assertEqual(lesson.next_step(before)["stage"],"concept")
        self.assertEqual(lesson.next_step(before,failure=True)["stage"],"symptom")
        done=before+["concept","build","follow-along","run"]
        self.assertEqual(lesson.next_step(done)["stage"],"prediction")
        done.extend(["prediction","result"])
        self.assertEqual(lesson.next_step(done)["stage"],"result")
        self.assertEqual(lesson.next_step(done,verified=True)["stage"],"recap")

    def test_agent_window_order(self):
        from showflow import Agent
        steps=Agent().plan("Build a Streamlit app using docs, Jupyter notebook, VS Code "
                           "and a standalone terminal then modify the chart")["outline"][1:]
        self.assertEqual([s["window"] for s in steps],
                         ["notebook","editor","docs","editor","terminal","app","editor","app"])
        explicit = Agent().plan("Start with Streamlit docs then build a JupyterLab notebook and Streamlit app")
        self.assertEqual(explicit["outline"][1]["window"], "docs")
        self.assertTrue(all(s.get("transition")=="mission-control" for s in steps[1:]))


class EditorReview(TestCase):
    def test_empty_editor_and_failed_capture(self):
        from PIL import ImageStat
        from showflow.review import content_region
        frame = Image.new("L", (640, 360), 30)
        self.assertEqual(ImageStat.Stat(content_region(frame, "editor")).stddev[0], 0)
        frame.paste(180, (22, 28, 88, 35))
        self.assertGreater(ImageStat.Stat(content_region(frame, "editor")).stddev[0], 3)
        self.assertEqual(ImageStat.Stat(content_region(frame, "browser")).stddev[0], 0)


class WorkbenchStartup(TestCase):
    def test_cdp_connected_before_first_window(self):
        from showflow.desktop import workbench
        engine = mock.Mock()
        context = mock.Mock(pages=[])
        engine.connect_over_cdp.return_value.contexts = [context]
        page = mock.Mock(url="vscode-file://vscode-app/out/workbench.html")
        context.wait_for_event.side_effect = lambda *a, **kw: context.pages.append(page)
        self.assertIs(workbench(engine, "http://127.0.0.1:8001", 1), page)
        context.new_cdp_session.assert_called_once_with(page)


class NativeFraming(TestCase):
    def test_terminal_keeps_square_pixels_and_clicks_aligned(self):
        from showflow.terminal_lesson import TerminalLesson
        x, y, w, h = TerminalLesson.crop
        self.assertEqual(w * 1080, h * 1920)
        self.assertTrue(0 <= x < x + w <= 2048 and 0 <= y < y + h <= 1080)
        self.assertEqual(TerminalLesson.pointer_position(960, 540), (x+w/2, y+h/2))

    def test_visible_line_stays_at_actual_size(self):
        from showflow.camera import plan_shots, tracking_edit
        geometry = dict(action="code_selection", role="code", box=[.49,.44,.06,.03],
                        context=[.35,.44,.3,.03], editor_bounds=[.28,.09,.99,.95])
        previous = SimpleNamespace(target=1.2, focus=(.5,.45))
        edit = tracking_edit(dict(native=True, instructor=True, geometry=geometry),
                             [], 60, dict(width=1920, height=1080), previous)
        self.assertEqual(edit["camera"], 1)
        self.assertEqual(plan_shots([edit], [120], 60, override=1.3)[1].target, 1.3)
        # A clipped expression is not treated as fully visible just because
        # the selected token fits.
        geometry["editor_bounds"] = [.28,.09,.6,.95]
        self.assertGreater(tracking_edit(dict(geometry=geometry), [], 60,
                                        dict(width=1920, height=1080))["camera"], 1)

    def test_typing_cannot_lend_a_phantom_zoom_to_the_next_selection(self):
        from showflow.camera import plan_shots, tracking_edit
        viewport = dict(width=1920, height=1080)
        typing = tracking_edit(dict(native=True, geometry=dict(action="code_selection")),
                               [(0, (600, 300, "text"))], 60, viewport)
        selection = tracking_edit(dict(native=True, geometry=dict(
            role="code", action="code_selection", editor_bounds=[.28,.09,.99,.95],
            context=[.35,.44,.3,.03], box=[.49,.44,.06,.03])), [], 60, viewport)
        self.assertFalse(plan_shots([typing, selection], [180, 240], 60))


class NarratedSteps(TestCase):
    def test_pause_after_block_but_never_cut_speech(self):
        from showflow import Teaching
        from showflow.direction import direct
        from showflow.lesson import sync_scene
        steps = [dict(scene=i, stage=["build"], surface="editor", native=True,
                      window_id=1, sync="action", keystrokes=[(.5, "key")],
                      geometry=dict(action="code_selection", event=.5, settled_at=2))
                 for i in (1, 2)]
        direct(steps, Teaching(approach="learn-by-building"), {})
        self.assertEqual(steps[0]["teaching_pause"], 0)
        self.assertGreater(steps[1]["teaching_pause"], 0)
        with TemporaryDirectory() as folder:
            pcm = Path(folder) / "voice.pcm"
            for seconds in (1, 4):
                pcm.write_bytes(bytes(seconds * 16000 * 2))
                frames = [None] * 120
                clip = sync_scene(frames, (0, pcm), steps[0], 60, "scene",
                                  "original", False, 16000, 0)
                self.assertEqual(clip[0], .5)
                self.assertGreaterEqual(len(frames)/60, max(2, .5 + seconds + .28))
