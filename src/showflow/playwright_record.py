"""Capture an existing Playwright Page without replaying or changing its script."""
import asyncio
from contextlib import contextmanager, asynccontextmanager, nullcontext
from io import BytesIO
from pathlib import Path
import subprocess
if __package__:
    from .credentials import child_env
else:
    from credentials import child_env
import tempfile
from time import monotonic

from PIL import Image
if __package__:
    from .privacy import Privacy
    from .evidence import Guard, PROBE, sidecar
else:
    from privacy import Privacy
    from evidence import Guard, PROBE, sidecar


class _Session:
    def __init__(self, folder, output, fps, initial):
        self.root = Path(folder)
        self.output = Path(output).resolve()
        if self.output.suffix.lower() != '.mp4' or fps not in (30,60):
            raise ValueError('Choose an MP4 path and 30 or 60 fps')
        self.fps = fps
        self.output.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(BytesIO(initial)) as im:
            self.width,self.height = im.size
        self.size = dict(width=self.width,height=self.height)
        self.times = []
        self.receive({'data':initial})

    def receive(self, frame):
        now = monotonic()
        (self.root/f'{len(self.times)}.jpg').write_bytes(frame['data'])
        self.times.append(now)

    def finish(self):
        # Preserve quiet periods even if Chromium emits no new frames.
        times = self.times + [monotonic()+.45]
        with (self.root/'frames.txt').open('w') as f:
            for i,(a,b) in enumerate(zip(times,times[1:])):
                f.write(f"file '{i}.jpg'\noption framerate 1000\nduration {b-a:.6f}\n")
            f.write(f"file '{len(self.times)-1}.jpg'\noption framerate 1000\n")
        w,h = self.width+self.width%2,self.height+self.height%2
        filt = (f'scale={w}:{h}:force_original_aspect_ratio=decrease,'
                f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={self.fps}')
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','frames.txt',
                        '-vf',filt,'-c:v','libx264','-threads','4','-preset','veryfast',
                        '-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(self.output)],
                       cwd=self.root,check=True,env=child_env())


@contextmanager
def record_page(page, output, *, fps=60, show_actions=False, authenticity="strict", provenance=False, privacy=Privacy()):
    """Yield the same sync Page and save a silent MP4 on successful exit."""
    guard = Guard(authenticity)
    with tempfile.TemporaryDirectory() as tmp:
        init = page.add_init_script(script=privacy._script())
        guard.attach(page)
        try:
            for frame in page.frames:
                frame.evaluate(privacy._script())
            source = guard.check(page.url, page.evaluate(PROBE) if guard.enabled else "")
            session = _Session(tmp,output,fps,page.screenshot(type='jpeg',quality=94))
            cast = page.screencast
            with cast.start(on_frame=session.receive,quality=94,size=session.size):
                with cast.show_actions() if show_actions else nullcontext():
                    yield page
            end = guard.check(page.url, page.evaluate(PROBE) if guard.enabled else "")
            session.receive({'data':page.screenshot(type='jpeg',quality=94)})
        finally:
            guard.detach()
            if init is not None:
                init.close()
            for frame in page.frames:
                if not frame.is_detached() and not page.is_closed():
                    frame.evaluate("window.__sfPrivacy?.dispose()")
        session.finish()
        if provenance:
            sidecar(output, dict(guard.report("direct"), start_origin=source, end_origin=end))


@asynccontextmanager
async def async_record_page(page, output, *, fps=60, show_actions=False, authenticity="strict", provenance=False, privacy=Privacy()):
    """Async counterpart of record_page. Encoding runs off the event loop."""
    guard = Guard(authenticity)
    with tempfile.TemporaryDirectory() as tmp:
        init = await page.add_init_script(script=privacy._script())
        guard.attach(page)
        try:
            for frame in page.frames:
                await frame.evaluate(privacy._script())
            source = guard.check(page.url, await page.evaluate(PROBE) if guard.enabled else "")
            session = _Session(tmp,output,fps,await page.screenshot(type='jpeg',quality=94))
            cast = page.screencast
            async with await cast.start(on_frame=session.receive,quality=94,size=session.size):
                async with await cast.show_actions() if show_actions else nullcontext():
                    yield page
            end = guard.check(page.url, await page.evaluate(PROBE) if guard.enabled else "")
            session.receive({'data':await page.screenshot(type='jpeg',quality=94)})
        finally:
            guard.detach()
            if init is not None:
                await init.close()
            for frame in page.frames:
                if not frame.is_detached() and not page.is_closed():
                    await frame.evaluate("window.__sfPrivacy?.dispose()")
        await asyncio.to_thread(session.finish)
        if provenance:
            await asyncio.to_thread(sidecar, output, dict(guard.report("direct"), start_origin=source, end_origin=end))
