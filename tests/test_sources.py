import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from contextlib import redirect_stdout
from io import StringIO
from showflow.director import drive
from showflow.sources import attach,lookup,matches,save_sources


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        self.ref=dict(component='Streamlit',url='https://docs.streamlit.io/get-started/installation',
                      excerpt='pip install streamlit\nstreamlit hello')

    def test_matching(self):
        self.assertTrue(matches(self.ref['excerpt'],'pip  install streamlit'))
        for s in ('pip install stream','pip install Streamlit','streamlit hello --wrong',
                  'pip install streamlit streamlit hello'):
            self.assertFalse(matches(self.ref['excerpt'],s))
        with self.assertRaises(ValueError):
            attach(dict(caption='Try `streamlit helo`'),{}, {1:self.ref})
        with self.assertRaises(ValueError):
            attach(dict(caption='Set up Streamlit'),dict(technical=True),{})
        with self.assertRaises(ValueError):
            attach(dict(caption='Set up Streamlit'),dict(sources=[99]),{})

    def test_adapt_and_edit(self):
        step=dict(caption='Use `python -m streamlit hello`.')
        attach(step,dict(sources=[1],adaptation='Invoke the package through Python.'),{1:self.ref})
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'record.mp4'
            save_sources(out,[dict(step,caption='Use `streamlit hello`.')])
            row=json.loads(out.with_suffix('.sources.json').read_text())[0]
            self.assertTrue(row['caption_changed'])
            self.assertEqual(row['matched'],['streamlit hello'])
            self.assertIn('Python',row['adaptation'])

    def test_preflight(self):
        with tempfile.TemporaryDirectory() as tmp,patch('showflow.director.Tools') as tools,patch('showflow.director.lookup',return_value=self.ref):
            tools.return_value.scan.return_value={}
            tools.return_value.step.side_effect=lambda req:dict(caption=req['caption'])
            perform=Mock(return_value=dict(timing={},video_end=3,geometry={}))
            ops=[dict(tool='docs',url=self.ref['url'],component='Streamlit',query='installation'),
                 dict(caption='Run `streamlit helo`.'),dict(caption='Run `streamlit hello`.'),dict(tool='finish')]
            log=StringIO()
            with redirect_stdout(log):
                drive(None,dict(intent='Example',grounded=True),ops,Path(tmp)/'tour.mp4',perform)
            self.assertEqual(perform.call_count,1)
            self.assertEqual(perform.call_args.args[0]['references'],[self.ref])
            self.assertIn('retry',log.getvalue())

    def test_isolated_context(self):
        page=Mock()
        context=page.context.browser.new_context.return_value
        doc=context.new_page.return_value
        doc.url=self.ref['url']
        doc.locator.return_value.first.inner_text.return_value=self.ref['excerpt']
        result=lookup(page,doc.url,'pip install streamlit','Streamlit')
        self.assertEqual(result['excerpt'],self.ref['excerpt'])
        context.close.assert_called_once()
        page.goto.assert_not_called()
        with self.assertRaises(ValueError):
            lookup(page,'https://example.org/?token=foo','example','Example')
