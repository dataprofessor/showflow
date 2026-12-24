import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from showflow import Caption, lesson, series
from showflow.targets import placement
from showflow.themes import THEMES, themed


class InstructionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_theme_override(self):
        self.assertEqual(Caption().style,'compact')
        for name in THEMES:
            config=Caption(theme=name,enabled=True,accent='#123456')
            self.assertEqual(config.accent,'#123456')
            self.assertEqual(config.style,themed(dict(caption_theme=name))['caption_style'])
            config.options()
        with self.assertRaises(ValueError):
            Caption(theme='unknown')
        self.assertEqual(Caption(position='auto',avoid_obstruction=False).options()['caption_align'],'bottom-center')

    def test_config(self):
        f=self.root/'showflow.toml'
        f.write_text('[captions]\nenabled=true\ntheme="developer"\n[cursor]\nspeed=0.8\n[narration]\nenabled=false')
        options,voice=series.load(f)
        self.assertEqual(options['captions'].font,'mono')
        self.assertEqual(options['cursor'].speed,.8)
        self.assertFalse(voice)
        f.write_text('[narration]\nprovider="fish"\nenabled=true')
        with self.assertRaises(ValueError):
            series.load(f)

    def test_evidence(self):
        steps=[dict(heading='Open'),dict(text='Explore')]
        times={'scene_timing':[dict(start=0),dict(start=4)],'fps':30,'frames':180}
        rows,method=lesson.automatic(None,steps,6,times)
        self.assertEqual((method,rows[1]['start']),('project',4))
        with self.assertRaises(ValueError):
            lesson.automatic(None,steps,8,times)
        with patch.object(lesson,'changes',return_value=None), self.assertWarns(UserWarning):
            rows,method=lesson.automatic(None,steps,6)
        self.assertEqual((method,rows[1]['start']),('reading time',3))

    def test_renders(self):
        video=Path(__file__).resolve().parents[1]/'docs/media/streamlit.mp4'
        style=Caption(theme='light',enabled=True)
        path=style.preview(video,at=1,output=self.root/'frame.png',heading='Preview')
        with Image.open(path) as img:
            self.assertEqual(img.size,(1920,1080))
        sheet=style.compare(video,themes=['minimal','developer'],output=self.root/'themes.png')
        with Image.open(sheet) as img:
            self.assertEqual(img.size,(1920,584))
        with self.assertRaises(FileExistsError):
            style.preview(video,at=0,output=path,text='Again')

    def test_action_sync(self):
        pcm=self.root/'clip.pcm'
        pcm.write_bytes(bytes(48000))
        frames=[1]+[2]*44
        offset,_=lesson.sync_scene(frames,(.18,pcm),dict(geometry={'event':2},speed=2),
                                   30,'action','original',True,24000,.18)
        self.assertEqual(offset,1)
        self.assertEqual(len(frames),69)
        self.assertEqual(set(frames[1:]),{2})
        # Invalid late timestamps must never create an unbounded hold.
        late,_=lesson.sync_scene([1,2],(.18,pcm),dict(geometry={"event":9999}),30,
                                 "action","original",True,24000,.18)
        self.assertAlmostEqual(late,.18)

    def test_placement(self):
        edit=dict(geometry=dict(avoid=[[.4,.89,.1,.04]]))
        self.assertEqual(placement('auto',edit,None,30),'top-center')
        self.assertEqual(placement('bottom-right',edit,None,30),'bottom-right')

    def test_subtitles(self):
        movie=self.root/'demo.mp4'
        names=lesson.write_tracks(movie,['vtt','srt'],[dict(caption='Use `x` < y & z')],
                                  [dict(start=59.9999,end=3610.001)])
        self.assertEqual(names,['demo.vtt','demo.srt'])
        self.assertIn('00:01:00,000 --> 01:00:10,001',movie.with_suffix('.srt').read_text())
        self.assertIn('Use x &lt; y &amp; z',movie.with_suffix('.vtt').read_text())
        with self.assertRaises(FileExistsError):
            lesson.check_tracks(movie,['vtt'])
