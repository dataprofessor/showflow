from pathlib import Path
from tempfile import TemporaryDirectory
import io
import json
import unittest
import wave
from showflow import keysound
from showflow import narration


class VoiceTests(unittest.TestCase):
    def test_reorder_and_fit(self):
        with TemporaryDirectory() as d:
            script = Path(d)/'script.json'
            script.write_text(json.dumps({'2':{'file':'two.wav','offset':.5},'1':{'text':'disabled'}}))
            with wave.open(str(Path(d)/'two.wav'),'wb') as f:
                f.setparams((1,2,16000,0,'NONE',''))
                f.writeframes(b'\0\0'*16000)
            clips = narration.prepare(script,[dict(scene=3),dict(scene=2)],3,d)
            self.assertEqual(list(narration.place(clips,{1:0,2:4})),[(4.5,clips[2][1])])
            frames=[1,2]
            narration.extend(frames,clips[2],60)
            self.assertEqual(len(frames),107)
            self.assertEqual(frames[1:],[2]*106)
            narration.extend(frames,clips[2],30)
            self.assertEqual(len(frames),107)

    def test_ducking(self):
        a,b = io.BytesIO(),io.BytesIO()
        notes=[(.1,'letter'),(.7,'space')]
        keysound.mix(a,notes,.7)
        keysound.mix(b,notes,.7,[(0,.4)])
        self.assertNotEqual(a.getvalue(),b.getvalue())
        self.assertEqual(a.getvalue()[24000:],b.getvalue()[24000:])

    def test_invalid_script(self):
        with TemporaryDirectory() as d:
            script = Path(d)/'script.json'
            for entry in ({'file':'../audio.wav'},{'text':' '},{'file':'hello.wav','offset':-1}):
                script.write_text(json.dumps({'1':entry}))
                with self.assertRaises(ValueError):
                    narration.prepare(script,[dict(scene=1)],1,d)
