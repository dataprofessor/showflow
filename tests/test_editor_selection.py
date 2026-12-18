import unittest
from showflow.editor_selection import requested_text,bounds


class EditorSelection(unittest.TestCase):
    def test_inference(self):
        step=dict(surface='editor',action='hover',caption='Call `pd.read_csv` here.')
        self.assertEqual(requested_text(step),'pd.read_csv')
        self.assertIsNone(requested_text(dict(step,highlight=False)))
        self.assertIsNone(requested_text(dict(step,surface='app')))
        self.assertIsNone(requested_text(dict(step,caption='Map `x` and `y`.')))
        self.assertEqual(requested_text(dict(step,highlight='x="Day"')),'x="Day"')

    def test_bounds(self):
        import shutil
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page()
            page.set_content('<div class="view-lines" style="font:16px monospace"><div class="view-line"><span>st.</span><span>bar_chart</span>(</div><div class="view-line">&nbsp;&nbsp;x="x"</div><div class="view-line">)</div></div>')
            step=dict(surface='editor',action='hover',highlight='st.bar_chart(\n  x="x"\n)')
            rows=page.locator('.view-line')
            block=bounds(rows.first,step)
            self.assertEqual(block['rows'],3)
            self.assertEqual(block['column'],2)
            self.assertGreater(block['to'][1],block['from'][1])
            self.assertEqual(bounds(rows.first,dict(step,highlight='st.bar_chart'))['count'],12)
            with self.assertRaises(ValueError):
                bounds(rows.nth(1),dict(step,highlight='x'))
            self.assertEqual(bounds(rows.nth(1),dict(step,highlight='x',occurrence=2))['column'],7)
            self.assertEqual(bounds(rows.nth(1),dict(step,highlight='"x"'))['count'],3)
            browser.close()

    def test_sidebar_limits(self):
        from showflow.editor_selection import sidebar_delta
        self.assertEqual(sidebar_delta(None),0)
        self.assertEqual(sidebar_delta(dict(width=300,overflow=0)),0)
        self.assertEqual(sidebar_delta(dict(width=300,overflow=.5)),13)
        self.assertEqual(sidebar_delta(dict(width=300,overflow=500)),120)
        self.assertEqual(sidebar_delta(dict(width=170,overflow=40)),0)

    def test_sidebar_block(self):
        from playwright.sync_api import sync_playwright
        from showflow.editor_selection import SIDEBAR,sidebar_delta
        import shutil
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page()
            page.set_content("""
                <style>body{margin:0;display:flex;font:16px monospace}
                .sidebar{width:300px;height:300px}
                .editor-scrollable{width:160px;height:300px;overflow:hidden}
                .monaco-sash{position:absolute;left:298px;width:4px;height:300px}</style>
                <div class="part sidebar"></div>
                <div class="monaco-sash vertical"></div>
                <div class="editor-scrollable"><div class="view-lines">
                <div class="view-line">call(</div>
                <div class="view-line">this_argument_is_clipped)</div>
                </div></div>""")
            row=page.locator('.view-line').first
            self.assertEqual(sidebar_delta(row.evaluate(SIDEBAR,1)),0)
            self.assertGreater(sidebar_delta(row.evaluate(SIDEBAR,2)),0)
            page.locator('.monaco-sash').evaluate("e=>e.classList.add('disabled')")
            self.assertIsNone(row.evaluate(SIDEBAR,2))
            browser.close()
