import shutil
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

from showflow.preferences import project_output, zoom_factor
from showflow.record import ready


class Preferences(unittest.TestCase):
    def test_zoom(self):
        for value in ('125%', 125, 1.25):
            self.assertEqual(zoom_factor(value), 1.25)
        for value in (True, 0, '24%', '301%', 'nan'):
            with self.assertRaises(ValueError):
                zoom_factor(value)

    def test_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = project_output(None, 'demo', root)
            self.assertEqual(first, root / 'demo/demo.mp4')
            first.touch()
            second = project_output(None, 'demo', root)
            self.assertEqual(second, root / 'demo-02/demo.mp4')
            self.assertTrue(first.exists())
            self.assertEqual(project_output(first, 'demo'), first)

    def test_cursor_alignment(self):
        with sync_playwright() as w:
            browser = w.chromium.launch(executable_path=shutil.which('chromium'))
            for scale in (1, 2):
                page = browser.new_page()
                page._scale = scale
                page.set_content('<button style="width:100px">Click</button>')
                for factor in (1.25, .8, 1):
                    ready(page, {'zoom': factor})
                    width = page.locator('button').bounding_box()['width']
                    self.assertAlmostEqual(width, 100 * factor * scale, delta=.1)
                    page.mouse.move(350, 220)
                    rect = page.evaluate('window.__tourCursor.host.getBoundingClientRect().toJSON()')
                    self.assertAlmostEqual(rect['x'], 350, delta=.1)
                    self.assertAlmostEqual(rect['y'], 220, delta=.1)
            browser.close()


class AutoZoom(unittest.TestCase):
    def test_layout_fit(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
            for scale in (1, 2):
                page = browser.new_page(viewport={'width': 1920*scale, 'height': 1080*scale})
                page._scale = scale
                for width, height, expected in [(650, 300, 1.5), (1650, 500, 1), (600, 980, 1)]:
                    with self.subTest(scale=scale, width=width, height=height):
                        page.goto("about:blank")
                        page.set_content(f'<body style="background:#111;color:white">'
                                         f'<main style="width:{width}px;margin:auto"><h1>Chart</h1>'
                                         f'<canvas width="{width}" height="{height}"></canvas>'
                                         '<button>Compare</button></main>')
                        ready(page, {'zoom': 'auto'})
                        self.assertEqual(page._zoom, expected)
                        self.assertLessEqual(page.locator('button').bounding_box()['y'], 1080*scale)
                        page.locator('main').evaluate("e=>e.style.width='90%'")
                        ready(page, {'zoom': 'auto'})
                        self.assertEqual(page._zoom, expected)
                page.close()
            browser.close()
