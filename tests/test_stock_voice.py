import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
import wave

from showflow import narration
from showflow import stock_voice


class StockTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.script = self.root/'voice.json'
        self.script.write_text(json.dumps({'1':{'text':'First.'},'2':{'text':'Second.'}}))
        self.engine = Mock()
        self.engine.get_voices.return_value = ['bf_emma','af_heart','ff_siwis']

    def test_route(self):
        with patch('showflow.stock_voice.load',return_value=self.engine) as load, patch('showflow.stock_voice.speak') as speak:
            def silent(engine,text,name,rate,path):
                with wave.open(str(path),'wb') as f:
                    f.setparams((1,2,24000,0,'NONE',''))
                    f.writeframes(bytes(48000))
            speak.side_effect = silent
            clips = narration.prepare(self.script,[{'scene':2},{'scene':1}],2,self.root,rate=.95)
            self.assertEqual(list(clips),[1,2])
            load.assert_called_once()
            self.assertEqual([call.args[1:4] for call in speak.call_args_list],
                             [('Second.','af_heart',.95),('First.','af_heart',.95)])

    def test_accents(self):
        self.assertEqual(stock_voice.voices(self.engine),['af_heart','bf_emma'])
        self.engine.create.side_effect = StopIteration
        for voice,lang in [('af_heart','en-us'),('bf_emma','en-gb')]:
            with self.assertRaises(StopIteration):
                stock_voice.speak(self.engine,'Hi',voice,1,self.root/'out.wav')
            self.assertEqual(self.engine.create.call_args.kwargs['lang'],lang)
        with self.assertRaises(ValueError):
            stock_voice.speak(self.engine,'Hi','invalid',1,self.root/'out.wav')

    def test_no_automatic_download(self):
        with patch('showflow.stock_voice.HOME',self.root),patch('showflow.stock_voice.download') as download:
            with self.assertRaisesRegex(ValueError,'Kokoro files'):
                narration.prepare(self.script,[{'scene':1}],2,self.root)
            download.assert_not_called()

    def test_conflicting_providers(self):
        with self.assertRaisesRegex(ValueError,'one voice backend'):
            narration.prepare(self.script,[{'scene':1}],2,self.root,kokoro_voice='af_heart',model='piper.onnx')
