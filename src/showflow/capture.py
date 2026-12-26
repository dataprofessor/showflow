"""Collect full frames separately from change-gated observation and playback."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from bisect import bisect_right
from itertools import accumulate
from time import monotonic
if __package__:
    from . import polish
else:
    import polish
import subprocess
if __package__:
    from .credentials import child_env
    from .toolbar import decorate
else:
    from credentials import child_env
    from toolbar import decorate

from PIL import Image, ImageChops, ImageStat
if __package__:
    from . import captions
    from .targets import placement
else:
    import captions
    from targets import placement

SIZE = dict(width=1920, height=984)


class Capture:
    def __init__(self, directory, scale=1, fps=60):
        self.fps = fps
        self.scale = scale
        self.viewport = {k:v*scale for k,v in SIZE.items()}
        self.root = Path(directory)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.jobs = []
        self.frames = []
        self.timeline = []
        self.chapters = []
        self.edits={}
        self.positions={}
        self.lengths={}
        self.camera={}
        self.elapsed = 0
        self.previous = None
        self.keyframes = []

    def receive(self, frame):
        self.add(frame['data'])

    def add(self, data):
        i = len(self.frames)
        now = monotonic()
        self.frames.append(now)
        self.jobs.append(self.worker.submit(self.save, i, now, data))
        return i

    def save(self, i, now, data):
        (self.root / f'{i}.jpg').write_bytes(data)
        with Image.open(BytesIO(data)) as im:
            if self.scale == 2 and im.size not in (tuple(self.viewport.values()), (3840,2160)):
                raise ValueError(f'Unexpected 4K source dimensions {im.size}')
            im.draft('L', (96, 60))
            thumb = im.convert('L').resize((96, 60))
        if (self.previous is None or now - self.keyframes[-1][1] >= 2 or
                ImageStat.Stat(ImageChops.difference(thumb, self.previous)).mean[0] >= 1.5):
            self.previous = thumb
            self.keyframes.append((i, now))

    def close(self):
        self.worker.shutdown()
        for job in self.jobs:
            job.result()

    def hold(self, i, seconds):
        self.timeline.append((i, seconds))
        self.elapsed += seconds

    def motion(self, first, last, max_gap=.10):
        # Preserve even small pointer movements. Limit pauses from browser stalls.
        for i in range(first, last):
            self.hold(i, min(max_gap, self.frames[i+1] - self.frames[i]))

    def title_frames(self):
        return sum(bool(self.style[name]) for name in ('intro','outro'))*polish.CARD_SECONDS*self.fps

    def prepare(self,index,edit,count):
        self.edits[index]=edit
        self.lengths[index]=count
        self.positions[index]=placement(captions.alignment(edit.get("caption_align",self.caption_align)),edit,self.camera.get(index),
            self.fps,self.positions.get(index-1,'center'),
            width=(self.caption_sequence.width/1920 if getattr(self,'caption_sequence',None) else 1),
            height=self.caption_depth())

    def caption_depth(self):
        seq=getattr(self,'caption_sequence',None)
        return (seq.height+48+self.layout.browser_padding)/1080 if seq else .13

    def render(self, target):
        with (self.root / 'frames.txt').open('w') as out:
            for i, duration in self.timeline:
                out.write(f"file '{i}.jpg'\noption framerate 1000\nduration {duration:.6f}\n")
            out.write(f"file '{i}.jpg'\noption framerate 1000\n")
        k = self.scale
        cmd=['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','frames.txt']
        filters=f'[0:v]fps={self.fps},setsar=1'
        for j,(start,end,_) in enumerate(self.chapters,1):
            filters=polish.interaction(self,cmd,filters,self.root,j,start)
        filters=decorate(cmd,filters,self.root,
                         self.toolbar.events,k,self.toolbar.top)
        filters=self.layout.place(cmd,filters,self.root,k)
        if getattr(self,'captions',False):
            captions.prepare_sequence(self,[dict(caption=t) for _,_,t in self.chapters])
            ends=list(accumulate(d for _,d in self.timeline))
            for j, (start, end, text) in enumerate(self.chapters, 1):
                times=[start+(end-start)*fraction for fraction in (.001,.5,.999)]
                ids=[self.timeline[min(bisect_right(ends,t),len(ends)-1)][0] for t in times]
                samples=[(self.root/f'{i}.jpg').read_bytes() for i in ids]
                samples=self.layout.caption_samples(samples,k)
                align=self.positions.get(j,self.caption_align)
                image=captions.subtitle(j,len(self.chapters),text,k,samples,self.caption_transparency,sequence=self.caption_sequence,align=align,layout=self.layout,caption_font=self.caption_font,badge=self.badge_color,text_transparency=self.caption_text_transparency)
                filters=captions.overlay(cmd,filters,self.root,j,image,k,(start,end),**self.caption_effects,caption_transparency=self.caption_transparency,
                                         total=len(self.chapters),fps=self.fps,align=align,top=self.toolbar.top,layout=self.layout)
        filters,extra=polish.titles(self,cmd,filters,self.root,True,True)
        subprocess.run(cmd+['-filter_complex',filters,'-t',str(self.elapsed+extra/self.fps),*getattr(self,'args',[
                            '-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p']),
                        '-movflags','+faststart',str(target.resolve())],cwd=self.root,check=True,env=child_env())
