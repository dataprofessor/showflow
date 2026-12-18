import tempfile
from pathlib import Path
from io import BytesIO
import subprocess
import unittest
from PIL import Image
from showflow.pipeline import Pipeline


class OverlayTest(unittest.TestCase):
    def test_static_holds(self):
        from showflow.camera import Shot
        from showflow.pipeline import compact
        original=Shot(1,1.16,60,63,63,399)
        frames=[('still',None)]*400
        kept,bars,shot,clock=compact(frames,[(222,b'tab')],original,11)
        self.assertLess(len(kept),170)
        self.assertEqual(shot.last,len(kept)-1)
        self.assertEqual(shot.rise,63)
        self.assertEqual(shot.fall,63)
        self.assertGreater(bars[0][0],shot.delay+shot.rise)
        self.assertIn('gte',clock)

    def test_positions_and_cache(self):
        with tempfile.TemporaryDirectory() as root:
            for run in range(2):
                work=Path(root)/str(run)
                work.mkdir()
                plan={'steps':[{}],'encoder':'cpu','cache_dir':str(Path(root)/'cache')}
                cap=Pipeline(work,1,60,plan,False)
                sprite=Image.new('RGBA',(144,144))
                sprite.paste('black',(60,60,70,70))
                cap.icons={'arrow':sprite.tobytes()}
                buf=BytesIO()
                Image.new('RGB',(1920,984),'white').save(buf,'JPEG')
                i=cap.add(buf.getvalue())
                cap.hold(i, .1)
                for n in range(12):
                    cap.pointers[len(cap.timeline)]=(200+n*20,300,'arrow')
                    cap.hold(i,1/60)
                cap.hold(i,.1)
                cap.chapters.append((0,cap.elapsed,'Test'))
                cap.submit()
                cap.close()
                out=work/'test.mp4'
                cap.render(out)
                cap.abort()
                self.assertEqual(cap.hits,run)
                data=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-vf',
                    'crop=600:2:0:304,format=gray','-f','rawvideo','-'])
                self.assertEqual(len(data),24*1200)
                measured=[next((x for x,p in enumerate(data[j:j+600]) if p<100),None)
                          for j in range(0,len(data),1200)]
                self.assertEqual(measured,[None]*6+list(range(200,440,20))+[None]*6)
