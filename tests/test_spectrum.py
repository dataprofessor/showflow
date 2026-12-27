import argparse
from io import BytesIO
import json
from pathlib import Path
import unittest
from types import SimpleNamespace

from PIL import Image, ImageDraw

from showflow import Browser, Recorder
from showflow.consistency import check_controls, layout_issues
from showflow.layout import Layout, SPECTRUM, add_layout_flags, replace_wallpaper


class SpectrumTests(unittest.TestCase):
    def test_all_combinations(self):
        self.assertEqual(set(SPECTRUM), {"light", "dark"})
        self.assertEqual(SPECTRUM["dark"].keys(), SPECTRUM["light"].keys())
        colors = set()
        for shade, names in SPECTRUM.items():
            for name, color in names.items():
                self.assertRegex(color, "^#[0-9A-F]{6},#[0-9A-F]{6}$")
                colors.add(color)
                for theme in ("dark", "light"):
                    rec = Recorder(theme=theme, background=name, background_theme=shade)
                    self.assertEqual(rec.plan["theme"], theme)
                    self.assertEqual(Layout.from_plan(rec.plan).background, color)
        self.assertEqual(len(colors), 100)

    def test_gallery_matches_package(self):
        gallery = Path(__file__).resolve().parents[1] / "docs/media/spectrum.html"
        colors, _ = json.JSONDecoder().raw_decode(gallery.read_text().split("const colors=", 1)[1])
        for theme, mapping in SPECTRUM.items():
            self.assertEqual(mapping, {c["name"].lower(): c[theme] for c in colors})

    def test_reexport_changes_only_exposed_desktop(self):
        data = BytesIO()
        Image.new("RGB", (256,128), "white").save(data, "JPEG")
        background = Image.new("RGB", (256,128), "#172164")
        rects = [(0,0,109,127), (144,0,255,127)]
        output = replace_wallpaper(data.getvalue(), background, rects, 1)
        with Image.open(BytesIO(output)) as frame:
            self.assertGreater(frame.getpixel((50,50))[0], 245)
            self.assertGreater(frame.getpixel((200,50))[0], 245)
            self.assertLess(frame.getpixel((126,50))[0], 35)
        with self.assertRaises(ValueError):
            replace_wallpaper(data.getvalue(), background, [(0,0,99999999,127)], 1)

    def test_cli_and_defaults(self):
        parser = argparse.ArgumentParser()
        add_layout_flags(parser)
        args = parser.parse_args(["--background", "sapphire", "--background-theme", "light"])
        plan = {k:v for k,v in vars(args).items() if v is not None}
        self.assertEqual(Layout.from_plan(plan).background, SPECTRUM["light"]["sapphire"])
        rec = Recorder(browser=Browser(name="safari", zoom=1.25), theme="dark", background="sapphire")
        self.assertEqual(rec.plan["browser_frame"], "safari")
        layout = Layout.from_plan(rec.plan)
        self.assertEqual(layout.background, "#1C4DB0,#080F30")
        self.assertEqual(layout.browser_padding, 54)
        self.assertEqual(Layout.from_plan(dict(rec.plan, browser_padding=0)).browser_padding, 0)
        self.assertEqual(Layout.from_plan({}).background, "aurora")
        for name, shade in [("mist", "dark"), ("sapphire", "auto"), ("unknown", None)]:
            with self.assertRaises(ValueError):
                Recorder(background=name, background_theme=shade)


class ConsistencyTests(unittest.TestCase):
    def test_missing_and_reversed_controls(self):
        im = Image.new("RGB", (768,432), "#202020")
        draw = ImageDraw.Draw(im)
        toolbar = SimpleNamespace(os="mac", top=80)
        edit = dict(native=True, surface="editor", geometry=dict(browser_left=970))
        box = (0,0,768,432)
        colors = ["#ff5f57","#febc2e","#28c840"]
        for x, row in [(0,colors),(388,colors[::-1])]:
            for n,color in enumerate(row):
                left = x+9+12*n
                draw.ellipse((left,7,left+6,13), fill=color)
        self.assertEqual(check_controls(im, edit, box, toolbar), {"editor":True,"browser":False})
        self.assertFalse(check_controls(Image.new("RGB",im.size), edit, box, toolbar)["editor"])
        self.assertEqual(check_controls(im, dict(edit, expanded_from=0), box, toolbar), {})
        toolbar.os = "ubuntu"
        self.assertEqual(check_controls(im, edit, box, toolbar), {})

    def test_style_changes(self):
        base = {}
        metrics = dict(icon=False,controls=False,font=16,height=36)
        edit = dict(geometry=dict(window_metrics=metrics))
        self.assertFalse(layout_issues(edit,base,True))
        metrics.update(font=12,height=24,icon=True,overflow=True)
        self.assertEqual(len(layout_issues(edit,base,True)),4)
        self.assertEqual(len(layout_issues(edit,base,False)),3)
        self.assertEqual(layout_issues({},base,True),[])
