"""Check documentation discovery without requiring a browser or Zensical."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import docs_markdown as docs


class MarkdownTests(unittest.TestCase):
    def test_nested_links_and_example(self):
        code = 'print("[unchanged](../example.md)")'
        source = ('# Example\n\n[Home](../index.md#start)\n\n'
                  '??? example "Code"\n\n    ```python\n    ' + code + '\n    ```\n')
        text = docs.markdown(source, 'https://example.org/showflow/api/index.md')
        self.assertIn('[Home](https://example.org/showflow/index.md#start)', text)
        self.assertIn('### Code\n\n```python\n' + code + '\n```', text)

    def test_gallery(self):
        source = ('<div class="sf-playback"><button>Play</button></div>\n'
                  '<video aria-label="Demo" src="../media/demo.mp4"></video>')
        self.assertEqual(docs.markdown(source, 'https://example.org/showflow/visual/index.md'),
                         '[Demo](https://example.org/showflow/media/demo.mp4)\n')

    def test_incremental_build_and_missing_anchor(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(docs, 'SITE', Path(tmp)):
            path = Path('api/recorder.md')
            page = docs.html_path(path)
            page.parent.mkdir(parents=True)
            page.write_text('<head></head><h1 id="api">Recorder</h1>')
            base = 'https://example.org/showflow/'
            url = base + path.as_posix()
            for _ in range(2):
                docs.add_links(page, path, url)
            html = page.read_text()
            self.assertEqual(html.count('rel="alternate"'), 1)
            self.assertEqual(html.count('href="../../llms.txt"'), 1)
            self.assertIn('href="../recorder.md"', html)
            (docs.SITE / path).write_text(f'[Good]({url}#api)')
            docs.check_links(base, [path])
            (docs.SITE / path).write_text(f'[Bad]({url}#missing)')
            with self.assertRaisesRegex(ValueError, 'missing section'):
                docs.check_links(base, [path])
