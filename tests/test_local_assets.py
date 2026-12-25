import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from showflow import keysound, mission


class LocalAssetsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, SHOWFLOW_ASSET_DIR=tmp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_key_family_fallback(self):
        directory = self.root / 'keys'
        directory.mkdir()
        path = directory / 'enter00.wav'
        with wave.open(str(path), 'wb') as f:
            f.setparams((2, 2, 24000, 0, 'NONE', ''))
            f.writeframes(bytes([25, 0, 34, 0])*128)
        down, up = keysound.recorded_sample(path)
        self.assertEqual((down[0], up[0]), (25, 34))
        with patch.object(keysound, 'sample', wraps=keysound.sample) as synth:
            keysound.mix(io.BytesIO(), [(0, 'enter'), (.2, 'letter')], .65)
            synth.assert_not_called()
        bank = keysound.recorded_bank()
        self.assertEqual(bank['enter'], [path])
        self.assertEqual(len(bank['letter']), 17)

    def test_bundled_samples(self):
        bank = keysound.recorded_bank()
        self.assertEqual({k: len(v) for k, v in bank.items()},
                         dict(letter=17, symbol=5, space=2, enter=4, modifier=4, navigation=3))
        for paths in bank.values():
            for path in paths:
                down, up = keysound.recorded_sample(path)
                self.assertTrue(any(down) and any(up), path.name)

    def test_dock_sheet(self):
        path = self.root / 'dock.png'
        generic = mission.dock_layer(1)
        with self.assertRaises(FileNotFoundError):
            mission.dock_layer(1, 'custom')
        with self.assertRaises(ValueError):
            mission.dock_layer(1, 'unknown')
        Image.new('RGB', (1774, 887), 'red').save(path)
        self.assertEqual(generic.tobytes(), mission.dock_layer(1, 'modern').tobytes())
        self.assertNotEqual(generic.tobytes(), mission.dock_layer(1, 'minimal').tobytes())
        dock = mission.dock_layer(1, 'custom')
        self.assertEqual(dock.size, generic.size)
        self.assertEqual(dock.getpixel((38, 39)), (255, 0, 0, 255))
        self.assertNotEqual(generic.tobytes(), dock.tobytes())
        Image.new('RGB', (10, 10)).save(path)
        with self.assertRaisesRegex(ValueError, 'Dock'):
            mission.dock_layer(1, 'custom')
