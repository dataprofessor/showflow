"""Instructor timing and capture regressions. HTML here is a test fixture only."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from showflow import Recorder, credentials, gestures, lesson, narration, stock_voice


class InstructorTests(unittest.TestCase):
    def test_profiles(self):
        options = gestures.settings({'humanization':'instructor'}, {}, 2)
        self.assertEqual(options, gestures.settings({'humanization':'instructor'}, {}, 2))
        self.assertGreater(options['hesitation'], .25)
        self.assertEqual(gestures.settings({}, {'humanization':'precise'}, 0)['offset'], (0,0))
        for invalid in (dict(humanization='fastest'), dict(pause_mode='freeze'), dict(capture_speed='warp')):
            with self.assertRaises(ValueError):
                Recorder(**invalid)

    def test_settled_audio_fits_after_retiming(self):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder)/'speech.pcm'
            audio.write_bytes(bytes(2*24000*3))
            frames = list(range(120))
            shot = dict(speed=2, sync='settled', geometry=dict(event=.5, settled_at=3))
            clip = lesson.sync_scene(frames, (0,audio), shot, 60, 'scene','adaptive',False,24000,0,.5)
            self.assertEqual(clip[0],1.5)
            self.assertEqual(len(frames),300)
            self.assertEqual(frames[119:], [119]*181)

    def test_keep_live_and_explicit_holds(self):
        for shot in (dict(geometry=dict(pause_mode='live')), dict(explicit_hold=True)):
            self.assertEqual(narration.trim_pause([1]*360,[],dict(shot,action='show'),60,'adaptive',True),0)

    def test_local_voice_cache(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(credentials,'home',return_value=Path(folder)/'private'), \
                patch.object(stock_voice,'load'), patch.object(stock_voice,'speak',
                side_effect=lambda *args: args[-1].write_bytes(b'audio')) as speak:
            stats={'disk_hits':0}
            for rate in (1,1,1.2):
                list(stock_voice.render(['Welcome'],rate,folder,persistent=True,stats=stats))
            self.assertEqual(speak.call_count,2)
            self.assertEqual(stats['disk_hits'],1)

    def test_live_pause_and_edge_selection(self):
        with tempfile.TemporaryDirectory() as folder, Recorder(
                Path(folder)/'test', resolution='1080p',fps=30,cursor_speed=2,
                humanization='instructor',authenticity='fixture') as rec:
            rec.page.set_content("""<style>@keyframes spin{to{transform:rotate(360deg)}}
            aside{width:40px;height:40px;background:blue;animation:spin 1s linear infinite}</style>
            <div style="height:900px"></div><code id="fn">enumerate(items, start=0)</code>
            <aside></aside><div style="height:1600px"></div>""")
            rec.page.locator('#fn').evaluate("e=>e.scrollIntoView()")
            rec.explain([('start=0','Count from zero.')],target='#fn')
            self.assertEqual(rec.page.evaluate("getSelection().toString()"),'start=0')
            self.assertEqual(rec.writer.shots[0]['sync'],'settled')
            before=rec.cap.elapsed
            rec.pause(.4)
            self.assertAlmostEqual(rec.cap.elapsed-before,.4)
            self.assertEqual(len(rec.cap.chapters),1)
            self.assertGreater(rec.writer.shots[0]['geometry']['live_samples'],1)

    def test_cue_uses_actual_pcm_and_scene_speed(self):
        from showflow import Narration, voice_plan
        with patch.object(voice_plan,'segment',side_effect=[bytes(48000),bytes(72000)]):
            line=voice_plan.prepare(Narration(),'Counting starts at zero.', 'start=0','zero')
        self.assertAlmostEqual(line.cue,1.0625)
        with tempfile.TemporaryDirectory() as folder:
            edit=dict(scene=2,speed=2,geometry=dict(selection_at=4))
            clips=voice_plan.materialize({2:line},[edit],folder,{})
            clip=lesson.sync_scene([1]*120,clips[1],edit,60,'settled','adaptive',False,24000,0)
            self.assertAlmostEqual(clip[0]+line.cue,2)
        with self.assertRaises(ValueError):
            voice_plan.prepare(Narration(),'Count from zero.', 'start=0','one')

    def test_adaptive_repairs(self):
        frames=[1]*600
        edit=dict(action='show',geometry=dict(auto_hold=10))
        self.assertEqual(narration.trim_pause(frames,[],edit,60,'adaptive',False),240)
        frames=[1]*60
        edit=dict(switch_out=True,geometry=dict(auto_hold=.1,settled_at=.9))
        lesson.sync_scene(frames,None,edit,60,'scene','adaptive',False,24000,0)
        self.assertEqual(len(frames),144)

    def test_measured_live_hold_and_no_duplicate_speech(self):
        from showflow import Narration, voice_plan
        with tempfile.TemporaryDirectory() as folder, patch.object(
                voice_plan,'segment',return_value=bytes(48000)) as synth:
            with Recorder(Path(folder)/'live',resolution='1080p',fps=30,
                          narration=Narration(),humanization='instructor',
                          pause_mode='live',authenticity='fixture') as rec:
                rec.page.set_content('<h1>Live counter</h1><output>0</output>'
                                     '<script>setInterval(()=>document.querySelector("output").value++,60)</script>')
                rec.show('Live counter',hold=.1,narration='One.',sync='auto')
                scene=rec.writer.shots[-1]['geometry']
                self.assertGreater(scene['live_samples'],1)
                self.assertGreaterEqual(rec.cap.elapsed-scene['settled_at'],1.28)
            stats=rec.export(Path(folder)/'live.mp4',quality='fast',narration=True)
            self.assertEqual(synth.call_count,1)
            self.assertEqual(stats['live_extensions_s'][1],0)
            self.assertTrue(stats['narration']['planned'])
