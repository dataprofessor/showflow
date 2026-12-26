"""Check local word alignment and caption rendering independently of downloads."""
from unittest import TestCase
from unittest.mock import patch
import importlib.util

from showflow import Recorder, Narration, stock_voice, voice_plan, word_timing


class Words(TestCase):
    def test_requires_local_voice(self):
        with self.assertRaises(ValueError):
            Recorder(word_timing=True)
        with self.assertRaises(ValueError):
            Recorder(narration=Narration(volume=0),word_timing=True)

    def test_boundaries(self):
        words=({'text':'Start', 'start':.1, 'end':.4},
               {'text':'here.', 'start':.5, 'end':.9})
        row=dict(scene=1,start=3.,voice_start_s=1.)
        events=word_timing.timeline({1:voice_plan.Line(b'',.5,words)},[row])
        self.assertEqual(events[1]['start'],4.5)
        self.assertEqual(events[0]['end'],4.4)
        self.assertEqual(word_timing.captions(events).count('Dialogue:'),2)
        events[1]['text']=r'{\pos(3,4)}'
        self.assertNotIn(r'\pos',word_timing.captions(events))

    def test_one_utterance(self):
        with patch.object(word_timing,'synthesize',return_value=(bytes(96000),.73,())) as synth:
            line=voice_plan.prepare(Narration(),'Use enumerate here.', 'enumerate',word_timing=True)
        self.assertEqual(synth.call_count,1)
        self.assertEqual(line.cue,.73)
        self.assertEqual(synth.call_args.args[2].group(),'enumerate')

    def test_real_model(self):
        if not importlib.util.find_spec('onnx') or not all((stock_voice.HOME/n).exists() for n in stock_voice.FILES):
            self.skipTest('Install showflow[words] and download Kokoro to run this integration check')
        line=voice_plan.prepare(Narration(),'Set start to one.', 'start', word_timing=True)
        self.assertEqual([w['text'] for w in line.words],['Set','start','to','one.'])
        self.assertEqual(line.cue,line.words[1]['start'])
        self.assertLessEqual(line.words[-1]['end'],line.duration)
