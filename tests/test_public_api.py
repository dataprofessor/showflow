import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from showflow import Narration, Project, Recorder, Agent, credentials, export
from showflow import narration as speech

class PublicTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.script=self.root/'narration.json'
        self.script.write_text(json.dumps({'1':{'text':'Welcome'}}))
        buf=io.BytesIO()
        with wave.open(buf,'wb') as w:
            w.setparams((1,2,24000,0,'NONE',''))
            w.writeframes(bytes(48000))
        self.wav=buf.getvalue()
        self.edits=[{'scene':1},{'scene':1}]
        (self.root/'timeline.json').write_text(json.dumps(self.edits))
        (self.root/'project.json').write_text(json.dumps(dict(version=1,fps=30,scale=1,cursor='mac',layered=True,scenes=[{}])))
        self.voice=Narration(provider='fish',voice='test')

    def test_narration_opt_in(self):
        project=Project.load(self.root)
        self.assertIs(Agent().narration,False)
        with patch.object(speech,'prepare',return_value={}) as prepare:
            project.export(None,preflight=True)
            export(project,None,preflight=True)
            prepare.assert_not_called()
            project.export(None,narration=True,preflight=True)
            prepare.assert_called_once()
            self.assertEqual(prepare.call_args.args[0],self.script)

    def test_caption_preset_defaults(self):
        from showflow.quick import presets
        for name in ('tutorial', 'social', 'dataprofessor'):
            options = presets()[name]['captions'].options()
            self.assertTrue(options['captions'])
            self.assertEqual(options['caption_align'], 'bottom-left')
            self.assertEqual(options['caption_transparency'], .42)

    def test_caption_opacity(self):
        from showflow import Caption
        self.assertFalse(Caption().enabled)
        for style in ('compact', 'lower-third'):
            opts = Caption(enabled=True, style=style).options()
            self.assertEqual(opts['caption_align'], 'bottom-left')
            self.assertEqual(opts['caption_transparency'], .42)
        custom = Caption(position='top-right', transparency='65%').options()
        self.assertEqual(custom['caption_align'], 'top-right')
        from showflow.captions import transparency
        self.assertEqual(transparency(custom['caption_transparency']), .65)
        for opacity,expected in [(0,1),(1,0),("70%",.3)]:
            self.assertAlmostEqual(Caption(opacity=opacity).options()['caption_transparency'],expected)
            with patch('showflow.api.render_project') as render:
                export(self.root,'video.mp4',caption_opacity=opacity)
                self.assertAlmostEqual(render.call_args.kwargs['caption_transparency'],expected)
                self.assertNotIn('badge_color',render.call_args.kwargs)
        with self.assertRaises(ValueError):
            Caption(opacity=1.1).options()

    def test_credentials(self):
        f=self.root/'.env'
        f.write_text('FISH_API_KEY=demo')
        f.chmod(0o600)
        with patch.dict(os.environ,{'FISH_API_KEY':''}):
            self.assertEqual(credentials.credential('fish',f),'demo')
            if os.name=='posix':
                f.chmod(0o644)
                with self.assertRaises(PermissionError):
                    credentials.credential('fish',f)
            os.environ['FISH_API_KEY']='priority'
            self.assertEqual(credentials.credential('fish',f),'priority')
            self.assertNotIn('FISH_API_KEY',credentials.child_env())

    @patch.dict(os.environ,{'FISH_API_KEY':'fake'})
    @patch('showflow.hosted_voice.build_opener')
    def test_preflight(self,client):
        plan=self.voice.estimate(self.root,price_per_thousand=1)
        self.assertEqual((plan['max_requests'],plan['estimated_cost']),(1,.007))
        self.script.write_text(json.dumps({'1':{'text':'Ask'},'2':{'file':'missing.wav'}}))
        with self.assertRaises(FileNotFoundError):
            speech.prepare(self.script,[{'scene':1},{'scene':2}],2,self.root,tts='fish',voice='test')
        client.assert_not_called()

    @patch.dict(os.environ,{'FISH_API_KEY':'fake'})
    @patch('showflow.hosted_voice.build_opener')
    def test_cache(self,client):
        with patch('showflow.credentials.home',return_value=self.root),patch('showflow.hosted_voice.home',return_value=self.root):
            send=client.return_value.open
            send.side_effect=lambda *args,**kwargs:io.BytesIO(self.wav)
            voice=Narration(provider='fish',voice='test',persistent=True,pronunciation={'abc':'ABC'})
            for i in range(2):
                wav=voice.preview('abc',self.root/f'{i}.wav')
                with wave.open(str(wav)) as w:
                    self.assertEqual(w.getframerate(),24000)
            self.assertEqual(send.call_count,1)
            self.assertEqual(json.loads(send.call_args.args[0].data)['text'],'ABC')
            voice.clear_cache()
            self.assertFalse(list((self.root/'speech-cache').glob('*.wav')))
            stats={}
            parts=speech.prepare(self.script,self.edits,1,self.root,tts='fish',voice='test',stats=stats)
            self.assertEqual(parts[1],parts[2])
            self.assertEqual(stats['requests'],1)

    def test_project(self):
        self.assertEqual(Project.load(self.root).root,self.root)
        self.assertTrue(Agent().plan('build a Streamlit app')['requires_execution'])
        with self.assertRaises(ValueError):
            Narration(speed=0)
        with self.assertRaises(ValueError):
            Recorder(fps=23)

    def test_config(self):
        config=self.root/'config.toml'
        config.write_text('[tts]\nprovider="kokoro"\nvoice="am_michael"\nspeed=1.05')
        self.assertEqual(Narration.from_config(config,speed=1).voice,'am_michael')
        self.assertEqual(Narration().voice,'af_heart')

    def test_existing_page_and_reexport(self):
        from playwright.sync_api import sync_playwright
        import shutil
        from showflow import Audio
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
            page=browser.new_page(viewport=dict(width=720,height=480))
            page.set_content('<h1>Test</h1><button onclick="this.textContent=Number(this.textContent)+1">0</button>')
            with Recorder(authenticity="fixture", page=page,project=self.root/'new',resolution='1080p',fps=30,
                          captions=True,audio=Audio(keyboard=False,clicks=True)) as rec:
                with rec.scene(caption='Click once'):
                    page.get_by_role('button').click()
                rec.click('1',caption='Click again',narration='Hello',hold=.3)
            self.assertEqual(page.viewport_size['width'],720)
            self.assertEqual(page.get_by_role('button').inner_text(),'2')
            self.assertIsNone(page.evaluate('window.__tourCursor'))
            browser.close()
        self.assertEqual(Narration().estimate(rec.project)['lines'],1)
        stats=rec.export(self.root/'draft.mp4',quality='draft')
        self.assertEqual(stats['scenes'],2)
        stats=export(self.root/'new',self.root/'again.mp4',captions=False,narration=False,quality='draft')
        self.assertEqual(stats['narration']['requests'],0)
