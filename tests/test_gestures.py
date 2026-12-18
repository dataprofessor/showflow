import shutil
import unittest
from playwright.sync_api import sync_playwright
from showflow.record import ready, trajectory
from showflow.gestures import settings, aim, parking_point, scroll_entry


class Gestures(unittest.TestCase):
    def test_motion_settings(self):
        base=settings({}, {}, 0)
        self.assertEqual(base,settings({}, {}, 0))
        self.assertNotEqual(base['offset'],settings({}, {}, 1)['offset'])
        fixed=settings({'motion':{'curve':.1}}, {'motion':{'curve':0,'vary_clicks':False}},0)
        self.assertEqual(fixed['offset'],(0,0))
        path=list(trajectory(0,0,500,0,1,.5,60,base['curve']))
        self.assertGreater(max(abs(y) for x,y in path),15)
        self.assertEqual(path[-1],(500,0))
        self.assertTrue(all(y==0 for x,y in trajectory(0,0,500,0,1,.5,60,fixed['curve'])))

    def test_interactions(self):
        with sync_playwright() as w:
            browser=w.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page(viewport={'width':1920,'height':984})
            page.set_content('<input><p style="font-size:32px;width:max-content">Select some text</p><pre>Code</pre>')
            page._scale=1
            ready(page,{})
            def state(expr):
                return page.evaluate('window.__tourCursor.'+expr)
            field=page.locator('input')
            field.click()
            state('hide()')
            page.keyboard.type('test')
            self.assertTrue(state('hidden'))
            page.mouse.move(350,260)
            self.assertFalse(state('hidden'))
            for style,shape in [('grab','grab'),('grabbing','grabbing'),('zoom-in','zoom-in'),
                                ('zoom-out','zoom-out'),('copy','copy'),('ew-resize','ew'),
                                ('ns-resize','ns'),('not-allowed','blocked'),('crosshair','crosshair')]:
                page.evaluate('s=>document.body.style.cursor=s',style)
                state('paint()')
                self.assertEqual(state('kind'),shape)
            page.evaluate('document.body.style.cursor="auto"')
            text=page.locator('p')
            x,y,_=aim(text,position=[.02,.5])
            end,_,_=aim(text,position=[.96,.5])
            page.mouse.move(x,y)
            page.mouse.down()
            page.mouse.move(end,y,steps=10)
            page.mouse.up()
            self.assertIn('some',page.evaluate("getSelection().toString()"))
            self.assertIsNotNone(parking_point(page,text,'auto'))
            page.mouse.move(510,425)
            self.assertIsNone(parking_point(page,text,'auto'))
            browser.close()

    def test_sidebar_to_content(self):
        with sync_playwright() as w:
            browser=w.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page(viewport={'width':1200,'height':800})
            page.set_content("""
              <nav style="position:fixed;inset:0 auto 0 0;width:270px;overflow-y:auto">
                <div style="height:1600px">Sidebar</div></nav>
              <main style="margin-left:300px"><div style="height:1600px"></div>
              <h2>Scroll destination</h2></main>""")
            page._scale=1
            ready(page,{})
            page.mouse.move(120,340)
            target=page.locator('h2')
            x,y=scroll_entry(target)
            self.assertGreater(x,300)
            self.assertTrue(0<y<800)
            self.assertEqual(page.evaluate("scrollY"),0)
            page.mouse.move(x,y)
            self.assertIsNone(scroll_entry(target))
            browser.close()
