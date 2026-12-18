from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from playwright.sync_api import sync_playwright
from showflow.director import Tools,drive
from showflow.feedback import StaleTarget
from showflow.instructions import compile_plan
from showflow.pacing import timing,lead


class AgentTests(unittest.TestCase):
    def test_natural(self):
        plan=compile_plan('Open https://example.com\nClick "Docs"\nShow "Example"')
        self.assertEqual(plan['pace'],'natural')
        action=plan['steps'][1]
        self.assertNotIn('hold',action)
        nav=timing(plan['steps'][0],dict(navigation=True),2,'natural')
        code=dict(role='code',lines=6,words=28)
        reading=timing(action,code,1,'natural')
        self.assertGreater(reading['hold'],nav['hold'])
        self.assertLess(timing(action,code,1,'brisk')['hold'],reading['hold'])
        self.assertGreater(timing(action,code,1,'guided')['hold'],reading['hold'])
        self.assertEqual(timing(dict(action,hold=2),code,1,'natural')['hold'],2)
        self.assertGreater(lead(action,True,'natural'),lead(action,False,'natural'))
        long=dict(action,caption='read '*18)
        self.assertGreater(timing(long,{},1,'natural')['hold'],timing(long,{},4,'natural')['hold'])

    def test_live_tools(self):
        with tempfile.TemporaryDirectory() as folder,sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page()
            page.set_content('<button id="test">Start</button><input type=password value="hiddenValue"><div style="height:1800px"></div><pre>x = 123</pre>')
            output=Path(folder)/'demo.mp4'
            tools=Tools(page,output)
            entry=tools.scan('x = 123')['items'][0]
            self.assertEqual(tools.step(dict(id=entry['id'],action='show'))['action'],'scroll')
            button=tools.scan('Start')['items'][0]
            page.locator('#test').evaluate('b=>b.textContent="Changed"')
            with self.assertRaises(StaleTarget):
                tools.step(dict(action='click',id=button['id']))
            page.locator('#test').evaluate('b=>b.textContent="Start"')
            actions=[]
            def perform(step):
                actions.append(step)
                page.locator(step['target']).click()
                return dict(timing={},video_end=1,geometry={})
            log=StringIO()
            with redirect_stdout(log):
                drive(page,dict(intent='Open the example'),[
                    dict(tool='find',query='Start'),dict(tool='read',id=4),
                    dict(tool='check',text='Start'),dict(tool='screenshot'),
                    dict(action='click',id=4),dict(action='click',id=4),dict(tool='finish')
                ],output,perform)
            events=[json.loads(line) for line in log.getvalue().splitlines()]
            self.assertNotIn('hiddenValue',log.getvalue())
            self.assertTrue(events[3]['matched'])
            self.assertEqual(events[-1]['event'],'retry')
            self.assertEqual(len(actions),1)
            self.assertTrue(output.with_suffix('.state.jpg').exists())
            self.assertEqual(json.loads(output.with_suffix('.accepted.json').read_text())['steps'],actions)
            browser.close()
