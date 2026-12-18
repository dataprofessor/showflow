import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import wave

from showflow import hosted_voice
from showflow import narration


class HostedVoiceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.script = self.root/'script.json'
        self.script.write_text(json.dumps({'1': {'file': 'local.wav'}, '2': {'text': 'Hello'},
                                           '3': {'text': 'Skipped'}}))
        with wave.open(str(self.root/'local.wav'), 'wb') as audio:
            audio.setparams((1, 2, 24000, 0, 'NONE', ''))
            audio.writeframes(bytes(48000))
        self.wav = (self.root/'local.wav').read_bytes()

    def prepare(self, **options):
        return narration.prepare(self.script, [{'scene': 2}, {'scene': 1}], 3, self.root, **options)

    def test_providers(self):
        cases = [
            ('fish', 'api.fish.audio/v1/tts', 'Authorization', 'Bearer secret',
             dict(reference_id='demo', format='wav')),
            ('assemblyai', 'tts.us.assemblyai.com/v1/speech', 'Authorization', 'secret',
             dict(voice_id='demo', container='wav', stream=False, model_id='custom')),
            ('elevenlabs', 'api.elevenlabs.io/v1/text-to-speech/demo?output_format=wav_24000',
             'Xi-api-key', 'secret', dict(model_id='custom')),
        ]
        for provider, url, header, value, fields in cases:
            with self.subTest(provider=provider), TemporaryDirectory() as tmp, \
                    patch.dict(os.environ, {hosted_voice.KEYS[provider]: 'secret'}), \
                    patch('showflow.hosted_voice.build_opener') as factory:
                send = factory.return_value.open
                send.return_value = io.BytesIO(self.wav)
                clips = narration.prepare(self.script, [{'scene': 2}, {'scene': 1}], 3, tmp,
                                          tts=provider, voice='demo', tts_model='custom', rate=1.5)
                send.assert_called_once()
                req = send.call_args.args[0]
                self.assertEqual(req.full_url, 'https://' + url)
                self.assertEqual(req.get_header(header), value)
                if provider == 'fish':
                    self.assertEqual(req.get_header('Model'), 'custom')
                self.assertEqual(json.loads(req.data), dict(text='Hello', **fields))
                self.assertLess(clips[1][1].stat().st_size, clips[2][1].stat().st_size)

    @patch('showflow.hosted_voice.build_opener')
    def test_local_only(self, factory):
        narration.prepare(self.script, [{'scene': 1}], 3, self.root, tts='fish')
        with patch.dict(os.environ, {'FISH_API_KEY': ''}):
            with self.assertRaisesRegex(ValueError, 'FISH_API_KEY'):
                self.prepare(tts='fish', voice='demo')
        for options in [dict(tts='fish'), dict(tts='elevenlabs', voice='../x'),
                        dict(tts='assemblyai', kokoro_voice='af_heart'), dict(tts='unknown')]:
            with self.assertRaises(ValueError):
                self.prepare(**options)
        factory.assert_not_called()

    @patch.dict(os.environ, {'ASSEMBLYAI_API_KEY': 'secret'})
    @patch('showflow.hosted_voice.build_opener')
    def test_failures(self, factory):
        send = factory.return_value.open
        send.return_value = io.BytesIO(b'{"error":true}')
        with self.assertRaisesRegex(ValueError, 'WAV'):
            self.prepare(tts='assemblyai', voice='demo')
        send.side_effect = HTTPError('https://example.org', 401, 'secret', {}, None)
        with self.assertRaisesRegex(RuntimeError, '401') as error:
            self.prepare(tts='assemblyai', voice='demo')
        self.assertNotIn('secret', str(error.exception))
