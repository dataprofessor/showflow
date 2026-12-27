"""Offline corrections, speech timing, and verification of encoded output."""
import json
from pathlib import Path
import tempfile
import unittest
from time import monotonic
from unittest.mock import patch

from showflow import Recorder, Teaching
from showflow import lesson, repair, review
from showflow.cli import main


class RepairCycle(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.movie=self.root/'take.mp4'

    def test_reject_regression_and_isolate_scene(self):
        rows=[dict(scene=i,caption='Read this caption') for i in (1,2)]
        attempts=[]
        def render(path,edits):
            attempts.append(edits)
            scenes=[]
            for e in edits:
                hit='hold' in e
                issues=['Black frame'] if hit and e['scene']==2 else []
                scenes.append(dict(scene=e['scene'],start=0,end=5 if hit else .2,issues=issues))
            path.write_bytes(bytes([len(attempts)]))
            path.with_suffix('.qa.json').write_text(json.dumps(dict(scenes=scenes)))
            return {}
        stats=repair.optimize(self.movie,rows,True,render,2,'natural',monotonic())
        self.assertEqual(stats['corrections']['selected_pass'],2)
        self.assertEqual(self.movie.read_bytes(),bytes([3]))
        self.assertNotIn('hold',rows[0])
        self.assertNotIn('hold',attempts[2][1])
        self.assertEqual(stats['corrections']['remaining'],[(2,'Short reading time')])
        self.assertNotIn('Read this',self.movie.with_suffix('.corrections.json').read_text())

    def test_honor_explicit_timing(self):
        for key in ('explicit_hold','cut_frames','reuse'):
            row={'caption':'A longer caption',key:True}
            self.assertFalse(repair.suggest([row],dict(scenes=[dict(scene=1,start=0,end=.2)]),
                                              {(1,'Short reading time')}))

    def test_captions_follow_scene_numbers_and_reject_gaps(self):
        from showflow.narration import caption_script
        manifest=self.root/'speech.json'
        manifest.write_text(json.dumps({'1':{'text':'Choose the\nchart.'},
            '2':{'file':'voice.wav'},'3':{'text':'Check the result.'}}))
        edits=[dict(scene=3,caption='Old'),dict(scene=1),dict(scene=2,caption='Save')]
        caption_script(manifest,edits)
        self.assertEqual([row['caption'] for row in edits],
                         ['Check the result.','Choose the chart.','Save'])
        for number in (2,4):
            with self.assertRaisesRegex(ValueError,f'Scene {number} needs'):
                caption_script(manifest,[dict(scene=number)])
        with self.assertRaisesRegex(ValueError,'Scene 1 needs'):
            caption_script(manifest,[dict(scene=1,reuse=True)])

    def test_sync_auto(self):
        pcm=self.root/'line.pcm'
        pcm.write_bytes(bytes(48000))
        for action,stage,start in [('type',[],.5),('click',['result'],2),('show',['why'],0)]:
            frames=[1]*90
            edit=dict(action=action,stage=stage,geometry=dict(event=.5,settled_at=2))
            offset,_=lesson.sync_scene(frames,(0,pcm),edit,30,'auto','adaptive',False,24000,0)
            self.assertEqual(offset,start)
            self.assertGreaterEqual(len(frames)/30,start+1.6)
        self.assertEqual(lesson.sync_mode(dict(sync='scene',action='type'),'auto'),'scene')

    def test_motivation(self):
        teaching=Teaching()
        edits=[dict(scene=1,stage=['solution'])]
        result=teaching._review(edits,[dict(speech_s=1,final_s=3)],False,{})
        self.assertIn('spoken_motivation',[r['code'] for r in result['issues']])

    def test_real_export_with_retries(self):
        with Recorder(self.root/'capture',resolution='1080p',fps=30,
                      captions=True,authenticity='fixture') as rec:
            rec.page.set_content('<h1>Chapter one</h1>')
            rec.show('Chapter one',caption='Read',hold=.5)
            rec.show('Chapter one',caption='Next')
        project=rec.project.root
        timeline=project/'timeline.json'
        rows=json.loads(timeline.read_text())
        rows[-1]['caption']='Take a moment to read this paragraph before continuing to the next chapter.'
        timeline.write_text(json.dumps(rows))
        original=timeline.read_bytes()
        with self.assertRaises(ValueError):
            rec.export(self.movie,auto_correct=True,max_retries=True)
        with patch('showflow.narration.prepare',return_value={}) as prepare:
            stats=rec.export(self.movie,narration=True,quality='draft',auto_correct=True,subtitles='vtt')
            self.assertEqual(prepare.call_count,1)
        self.assertEqual(stats['corrections']['selected_pass'],1)
        self.assertEqual(stats['cache_hits'],1)
        self.assertEqual(timeline.read_bytes(),original)
        self.assertTrue(self.movie.with_suffix('.vtt').is_file())
        self.assertTrue(review.review_movie(self.movie)['matched_qa'])
        with self.assertRaises(FileExistsError):
            rec.export(self.movie,auto_correct=True)
        sidecar=self.movie.with_suffix('.qa.json')
        sidecar.write_text('{"sha256":"old"}')
        self.assertFalse(review.review_movie(self.movie)['matched_qa'])
        with patch('builtins.print'):
            main(['repair',str(project),'--draft','--max-retries','0'])
        stats=json.loads((self.root/'capture.repaired.export.json').read_text())
        self.assertEqual(stats['corrections']['retries'],0)
