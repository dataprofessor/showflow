import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from showflow import Browser, Recorder, Teaching
from showflow.mission import configure
from showflow.paired import Pair, widths


class PairedTests(unittest.TestCase):
    def test_ratio(self):
        for ratio in (.4, .5, .6):
            a, b = widths(ratio)
            self.assertEqual(a + 20 + b, 1920)
            self.assertAlmostEqual(a / 1900, ratio)
        for value in (0, 1, True, float("nan"), "0.5"):
            with self.assertRaises(ValueError):
                widths(value)
        with self.assertRaises(ValueError):
            Recorder(layout="unrecognized")

    def test_unreadable_fallback_restores_both(self):
        for automatic in (True, False):
            pair = Mock()
            pair.prepare.return_value = False
            if automatic:
                self.assertFalse(Pair.enter(pair, automatic))
            else:
                with self.assertRaises(ValueError):
                    Pair.enter(pair, automatic)
            pair.restore.assert_called_once()
            pair.editor.scene.assert_not_called()

    def test_expansion_is_continuous_only_for_the_visible_pair(self):
        for previous, switch in [(dict(window_id=1, paired_window=2), False),
                                 (dict(window_id=1), True),
                                 (dict(window_id=1, paired_window=3), True)]:
            steps = [previous, dict(window_id=2, expanded_from=1)]
            for i, step in enumerate(steps):
                configure(step, steps, i)
            self.assertEqual(steps[0]["switch_out"], switch)
            self.assertEqual(steps[1]["switch_in"], switch)

    @unittest.skipUnless(os.getenv("SHOWFLOW_PAIR_ENV"), "Needs VS Code, VTE, X11 and Streamlit")
    def test_live_auto_layout_preserves_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = root / "app.py"
            app.write_text('import streamlit as st\nst.title("First")\n')
            url = "http://127.0.0.1:8592"
            with Recorder(root/"demo", resolution="1080p", layout="auto", teaching=Teaching(),
                          browser=Browser(theme="dark")) as rec:
                rec.open_editor(app, window="Code")
                editor = rec._native().page
                def check_mac_controls():
                    self.assertEqual(editor.locator(
                        ".part.titlebar .window-appicon:visible, "
                        ".part.titlebar .window-controls-container:visible").count(), 0)
                    controls = editor.locator(".part.titlebar .titlebar-left").evaluate(
                        """el => {
                            const dot = getComputedStyle(el, '::before');
                            return [dot.backgroundColor, dot.boxShadow];
                        }""")
                    self.assertEqual(controls[0], "rgb(255, 95, 87)")
                    self.assertIn("rgb(254, 188, 46)", controls[1])
                    self.assertIn("rgb(40, 200, 64)", controls[1])

                check_mac_controls()
                editor.evaluate("""() => {
                    window.sidebarClicks = 0;
                    document.addEventListener("click", e => {
                        if (e.isTrusted && e.target.closest('[aria-label^="Toggle Primary Side Bar"]'))
                            window.sidebarClicks++;
                    }, true);
                }""")
                rec.open_terminal(window="Shell", env=os.environ["SHOWFLOW_PAIR_ENV"])
                rec.run("streamlit run app.py --server.port 8592", wait_for_url=url)
                rec.open(url, window="app", ready_selector="h1")
                page = rec.page
                viewport = page.viewport_size
                start = page.evaluate("performance.timeOrigin")
                rec.switch_window("Code", stage="refinement")
                check_mac_controls()
                self.assertEqual(editor.evaluate("window.sidebarClicks"), 1)
                self.assertFalse(editor.locator(".part.sidebar").first.is_visible())
                self.assertLess(page.viewport_size["width"], viewport["width"])
                with self.assertRaises(ValueError):
                    rec.save(ready_selector="text=First")
                rec.replace("First", "Second")
                rec.save(ready_selector="text=Second", stage="result")
                rec.expect_text("Second")
                rec.layout("single", window="app")
                self.assertIs(rec.page, page)
                self.assertEqual(page.viewport_size, viewport)
                self.assertEqual(start, page.evaluate("performance.timeOrigin"))
                rec.expect_text("Second")
            self.assertIn("First", app.read_text())

    def test_drag_uses_observed_pointer_not_intended_path(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import patch

        pair = object.__new__(Pair)
        pair.editor = SimpleNamespace(xy=(150, 70))
        pair.rec = SimpleNamespace(plan={"cursor_speed": .5})
        timeline = []
        pair.cap = SimpleNamespace(fps=60, timeline=timeline, cursor_overrides={},
                                   hold=lambda idx, sec: timeline.append((idx, sec)))
        pair.k = 2
        pair.store = lambda frame: frame
        mouse = pair.mouse = Mock()
        mouse.capture.return_value = nullcontext()
        mouse.sample.side_effect = lambda x,y,held: (113,76) if held and x==111 else (x,y)
        draw = Mock(return_value=5)
        with patch("showflow.paired.trajectory", side_effect=[[], [(111,75), (135,80)]]):
            pair.drag(1,(100,70),(135,80),draw,move=True)
        self.assertEqual([call.args for call in draw.call_args_list], [(0,0),(13,6),(35,10)])
        self.assertEqual([call.args for call in mouse.button.call_args_list], [(1,), (0,)])
        self.assertIn((226,152,"grabbing"), pair.cap.cursor_overrides.values())
        self.assertEqual(pair.editor.xy, (135,80))
        self.assertEqual(pair.cap.cursor_overrides[len(timeline)-1], (270,160,"grab"))

    def test_resize_keeps_editor_density(self):
        from showflow.desktop import UI_SCALE
        for scale in (1, 2):
            pair = object.__new__(Pair)
            pair.editor = Mock()
            pair.k = scale
            for width in (1920, 1381, 1140, 950):
                pair.metrics(width)
                params = pair.editor.page._metrics.send.call_args.args[1]
                self.assertEqual(params["deviceScaleFactor"], UI_SCALE * scale)
                self.assertEqual(params["width"], round(width/UI_SCALE))

    def test_window_edges_move_with_the_capture(self):
        from PIL import Image
        from showflow.layout import window_layer, rounded_mask
        background=Image.new("RGB",(1920,1080),"white")
        area=(96,54,1728,972)
        pair=((0,0,949,1079),(970,0,1919,1079))
        frame=window_layer(background,area,pair,1,1)
        self.assertTrue(any(0<a<255 for a in frame.getchannel("A").crop((969,54,987,72)).tobytes()))
        self.assertEqual(frame.getpixel((1100,80))[3],0)
        self.assertLess(frame.getpixel((960,500))[0],245)
        self.assertLess(frame.getpixel((1200,1035))[0],frame.getpixel((1200,45))[0])
        moved=window_layer(background,area,[pair[0]],1,1)
        self.assertEqual(moved.getpixel((1200,1035)),(255,255,255,255))
        overlap=window_layer(background,area,[pair[0],(700,0,1919,1079)],1,1)
        self.assertTrue(0<overlap.getpixel((721,500))[3]<255)
        for k in (1,2):
            mask=rounded_mask((100*k,100*k),(0,0,100*k-1,100*k-1),17*k)
            self.assertGreater(len(mask.getcolors()),10)
            self.assertEqual(mask.getpixel((0,0)),0)
            self.assertEqual(mask.getpixel((45*k,0)),255)

    def test_paired_wallpaper_has_no_outer_shadow(self):
        from io import BytesIO
        from PIL import Image
        from showflow.layout import matte, wallpaper
        background = wallpaper("tide", (1920, 1080))
        frame = Image.open(BytesIO(matte("tide", 54, 1, paired=True)[0]))
        for xy in [(1670, 53), (1824, 540), (95, 540), (1700, 1027)]:
            self.assertEqual(frame.getpixel(xy), (*background.getpixel(xy), 255))
        self.assertEqual(frame.getpixel((1700, 540))[3], 0)
