"""Background chapter encoding with independent, frame-indexed cursor overlays."""
from bisect import bisect_left
from dataclasses import replace
if __package__:
    from . import polish
else:
    import polish
import base64
import hashlib
from functools import lru_cache
import json
import os
import shutil
import subprocess
if __package__:
    from .credentials import child_env
else:
    from credentials import child_env
import tempfile
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from time import monotonic

from PIL import Image
if __package__:
    from . import captions
    from .layout import Layout
    from .camera import plan_shots, tracking_edit, render_camera, project, editor_camera
else:
    import captions
    from layout import Layout
    from camera import plan_shots, tracking_edit, render_camera, project, editor_camera

if __package__:
    from .capture import Capture
    from .toolbar import decorate
else:
    from capture import Capture
    from toolbar import decorate

PRESETS = {'preview':'ultrafast','fast':'ultrafast','balanced':'superfast','quality':'veryfast'}


def frame_clock(stamps):
    """Bound FFmpeg expression depth even with hundreds of variable typing holds."""
    terms=["N"]
    previous=-1
    for index,stamp in enumerate(stamps):
        gap=stamp-previous-1
        if gap:
            terms.append(f"{gap}*gte(N,{index})")
        previous=stamp
    while len(terms)>1:
        terms=["("+"+".join(terms[i:i+8])+")" for i in range(0,len(terms),8)]
    return terms[0]


def compact(frames, bars, shot, fade):
    """Render one copy of static holds, preserving every moving or fading frame."""
    last=len(frames)-1
    events={at for at,_ in bars}
    keep=[]
    for i,frame in enumerate(frames):
        if (i<=fade or i>=last-fade or i in events or frame!=frames[i-1]
                or (shot and (shot.delay<=i<=shot.delay+shot.rise or i>=last-shot.fall))):
            keep.append(i)
    if len(keep)==len(frames) or len(keep)<fade*4:
        return frames,bars,shot,None
    clock=frame_clock(keep)
    if len(clock)>8000:
        return frames,bars,shot,None
    if shot:
        shot=replace(shot,delay=bisect_left(keep,shot.delay),last=len(keep)-1)
    return [frames[i] for i in keep],[(bisect_left(keep,t),bar) for t,bar in bars],shot,clock


def project_track(frames,shot,source,output,pane=None):
    # Input positions are device pixels in the captured page, without toolbar.
    # Use the compacted camera clock, including when the mouse is stationary.
    w,h=source
    ow,oh=output
    result=[]
    for n,(key,pos) in enumerate(frames):
        if pos:
            x,y,kind=pos
            px,py=x*ow/w,y*oh/h
            left,top,right,bottom=pane or (0,0,ow,oh)
            if not pane or (left<=px<right and top<=py<bottom):
                width,height=right-left,bottom-top
                a,b,_,_=project(((px-left)/width,(py-top)/height,0,0),shot,n)
                px,py=left+a*width,top+b*height
                if pane:
                    px=min(right-1,max(left,px))
                    py=min(bottom-1,max(top,py))
            pos=(round(px),round(py),kind)
        result.append((key,pos))
    return result


def position_expr(points, axis):
    """Piecewise lookup on the overlay output frame number (one-based)."""
    if len(points)==1:
        return str(points[0][1][axis]-60)
    mid=len(points)//2
    return (f'if(lte(n,{points[mid][0]}),'
            f'{position_expr(points[:mid],axis)},{position_expr(points[mid:],axis)})')


@lru_cache(maxsize=16)
def benchmark_encoders(preset, scale, fps):
    """Time actual encode jobs once per size and preset. Ignore unusable devices."""
    scores={}
    for name in ('cpu','h264_nvenc','h264_videotoolbox','h264_qsv','h264_amf'):
        try:
            args=encoder_args(name,preset,scale,fps)
            start=monotonic()
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                f'testsrc2=s={1920*scale}x{1080*scale}:r={fps}','-frames:v','24',
                *args,'-f','null','-'],capture_output=True,check=True,timeout=12,env=child_env())
            scores[name]=monotonic()-start
        except (RuntimeError,subprocess.SubprocessError):
            continue
    if not scores:
        raise RuntimeError('No working H.264 encoder')
    return scores


@lru_cache(maxsize=16)
def _auto_encoder(preset, scale, fps, executable):
    return tuple(encoder_args('auto',preset,scale,fps))


def encoder_args(name, preset, scale, fps):
    if name=='benchmark':
        scores=benchmark_encoders(preset,scale,fps)
        name=min(scores,key=scores.get)
    cpu = ['-c:v','libx264','-threads','4','-preset',preset,'-crf','16','-pix_fmt','yuv420p']
    if name == 'cpu':
        return cpu
    # Probe a real frame at the requested resolution, not just the compiled encoder list.
    candidates = {
        'h264_nvenc':['-preset','p3','-cq','16','-b:v','0'],
        'h264_videotoolbox':['-b:v',f'{12*scale*scale}M','-allow_sw','0'],
        'h264_qsv':['-global_quality','16'],
        'h264_amf':['-quality','speed','-b:v',f'{12*scale*scale}M']}
    if name != 'auto' and name not in candidates:
        raise ValueError('Unknown encoder')
    for codec,opts in candidates.items():
        if name not in ('auto',codec):
            continue
        args=['-c:v',codec,*opts,'-pix_fmt','nv12']
        try:
            test=subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                f'color=s={1920*scale}x{1080*scale}:r={fps}','-frames:v','1',
                *args,'-f','null','-'],capture_output=True,timeout=5,env=child_env())
            if not test.returncode:
                return args
        except subprocess.TimeoutExpired:
            continue
    if name!='auto':
        raise RuntimeError(f'{name} unavailable for this format')
    return cpu


def sprites(browser, js, scale, style='mac'):
    # Reuse the very same shadow DOM and SVG symbols as the in-browser pointer.
    page=browser.new_page(viewport={'width':1200,'height':640})
    try:
        page.evaluate('k=>document.documentElement.style.zoom=k',scale)
        page.evaluate(js,[0,0,scale,style])
        names=page.evaluate('window.__tourCursor.atlas()')
        atlas=Image.open(BytesIO(page.screenshot(omit_background=True))).convert('RGBA')
        result={}
        for i,name in enumerate(names):
            x,y=(i%8)*144,(i//8)*144
            result[name]=atlas.crop((x,y,x+144,y+144)).tobytes()
        return result
    finally:
        page.close()


class Pipeline(Capture):
    def __init__(self, directory, scale, fps, plan, review):
        super().__init__(directory,scale,fps)
        self.style=polish.style(plan)
        self.cursor_style=plan.get('cursor_style','mac')
        self.project=None
        self.static={}
        self.camera={}
        self.output_height=None
        self.review=review
        self.draft=plan.get("draft",False)
        self.profile=plan.get('render_profile','balanced')
        encoder=plan.get('encoder','auto')
        preset=PRESETS[self.profile]
        self.args=(list(_auto_encoder(preset,scale,fps,shutil.which('ffmpeg')))
                   if encoder=='auto' else encoder_args(encoder,preset,scale,fps))
        self.layout=Layout.from_plan(plan)
        captions.configure(self,plan)
        self.cache=Path(plan['cache_dir']).resolve() if plan.get('cache_dir') else None
        if self.cache:
            self.cache.mkdir(parents=True,exist_ok=True)
        self.workers=plan.get('workers',1)
        if self.workers not in (1,2):
            raise ValueError('Choose 1 or 2 scene workers')
        self.pool=ThreadPoolExecutor(max_workers=self.workers)
        self.parts=[]
        self.endpoints={}
        self.switches={}
        self.offset=0
        self.pointers={}
        self.trace=[]
        self.data={}
        self.hashes={}
        self.hits=0
        self.encoder_s=0
        self.version=subprocess.check_output(["ffmpeg","-version"],env=child_env()).splitlines()[0]
        self.total=len(plan['steps'])

    def setup(self,browser,page,js):
        self.icons=sprites(browser,js,self.scale,self.cursor_style)
        if self.project:
            self.project.atlas(self.cursor_style,self.icons)
            other='mac' if self.cursor_style=='ubuntu' else 'ubuntu'
            self.project.atlas(other,sprites(browser,js,self.scale,other))
        self.page=page
        self.session=None if getattr(page,"_standalone",False) else page.context.new_cdp_session(page)

    def snapshot(self):
        if getattr(self.page,'_density',1)>1:
            data=self.page.screenshot(type='jpeg',quality=94,scale='device',caret='initial')
            if getattr(self.page,'_app_zoom',1)!=1:
                # The CSS viewport must be integral. Correct fractional edge rounding.
                with Image.open(BytesIO(data)) as im:
                    size=(self.viewport['width'],self.viewport['height'])
                    if im.size!=size:
                        buf=BytesIO()
                        im.resize(size,Image.Resampling.LANCZOS).save(buf,'JPEG',quality=95)
                        data=buf.getvalue()
            i=self.add(data)
        else:
            frame=self.session.send('Page.captureScreenshot',
                dict(format='jpeg', quality=94, fromSurface=True, optimizeForSpeed=True))
            i=self.add(base64.b64decode(frame['data']))
        self.register(i)
        return i

    def register(self,i):
        pos=self.page.evaluate("""()=>{const c=window.__tourCursor;
            return c.hidden?null:[Math.round(c.x),Math.round(c.y),c.kind]}""")
        if pos:
            k=getattr(self.page,'_density',1)
            self.static[i]=(round(pos[0]*k),round(pos[1]*k),pos[2])

    def hold(self,i,seconds):
        if i in self.static:
            self.pointers.setdefault(len(self.timeline),self.static[i])
        super().hold(i,seconds)

    def add(self,data):
        if self.review:
            return super().add(data)
        i=len(self.frames)
        self.frames.append(monotonic())
        self.save(i,self.frames[-1],data)
        return i

    def save(self,i,now,data):
        with Image.open(BytesIO(data)) as im:
            height=1080*self.scale if getattr(getattr(self,'page',None),'_native',False) else self.viewport['height']
            if im.size!=(self.viewport['width'],height):
                raise ValueError(f'Unexpected source dimensions {im.size}')
        key=hashlib.sha256(data).digest()
        self.data.setdefault(key,data)
        self.hashes[i]=key
        if self.review:
            super().save(i,now,data)

    def move(self,page,points,selecting=False):
        previous=None
        for i,(x,y) in enumerate(points):
            page.mouse.move(x,y)
            kind,hover=page.evaluate("""() => {
                const c=window.__tourCursor;
                const node=document.elementFromPoint(c.x,c.y);
                const next=node?.closest('a,button,input,select,[role=button],[tabindex]')||node;
                const changed=next!==c.previous;
                c.previous=next;
                return [c.kind,changed];
            }""")
            if selecting:
                page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))')
            if selecting or hover or previous!=kind or i%12==0:
                background=self.snapshot()
            previous=kind
            k=getattr(page,'_density',1)
            self.pointers[len(self.timeline)]=(round(x*k),round(y*k),kind)
            self.trace.append((round(self.elapsed*self.fps),round(x*k),round(y*k),kind))
            self.hold(background,1/self.fps)

    def submit(self, edit=None):
        if self.parts and self.parts[-1].done():
            self.parts[-1].result()
        if self.review and self.jobs:
            self.jobs[-1].result()
        index=len(self.chapters)
        start,end,title=self.chapters[-1]
        ticks=round(start*self.fps)
        frames=[]
        for n in range(self.offset,len(self.timeline)):
            i,d=self.timeline[n]
            start+=d
            until=round(start*self.fps)
            frames.extend([(self.hashes[i],self.pointers.get(n))]*(until-ticks))
            ticks=until
        if not frames:
            raise ValueError('Empty chapter')
        self.offset=len(self.timeline)
        unique={key:self.data[key] for key,_ in frames}
        self.data.clear()
        bars=self.toolbar.interval(ticks-len(frames),ticks) if hasattr(self,'toolbar') else []
        native=bool(edit and edit.get('native'))
        if native:
            bars=[]
        prior=self.camera.get(index-1)
        if edit and edit.get('camera')=='smart':
            edit=tracking_edit(edit,frames,self.fps,dict(self.viewport,height=1080*self.scale) if native else self.viewport,prior)
            if self.project:
                self.project.shots[-1]=edit
        if self.project:
            self.project.scene(frames,unique,bars)
        if edit:
            previous=prior.target if prior and not prior.fall else 1.0
            move=plan_shots([edit],[len(frames)],self.fps,previous=previous,origin=prior.focus if prior else (.5,.4),final=index==self.total)
            if move:
                self.camera[index]=move[1]
        self.prepare(index,edit or {},len(frames))
        self.parts.append(self.pool.submit(self.encode,index,title,frames,unique,bars))

    def encode(self,index,title,frames,unique,bars,caption_font=None):
        t=monotonic()
        work=self.root/str(index)
        work.mkdir()
        part=self.root/f'part{index}.mp4'
        k=self.scale
        edit=self.edits.get(index,{})
        for side,n in [('in',0),('out',len(frames)-1)]:
            if edit.get('switch_'+side):
                key,pos=frames[n]
                bar=next((data for at,data in reversed(bars) if at<=n),None)
                self.endpoints[index,side]=(unique[key],bar,pos,self.camera.get(index),n)
        align=self.positions.get(index,self.caption_align)
        subtitle=b''
        if self.captions and title:
            keys=[frames[n][0] for n in (0,len(frames)//2,-1)]
            samples=[unique[key] for key in keys]
            samples=self.layout.caption_samples(samples,k)
            subtitle=captions.subtitle(index,self.total,title,k,samples,edit.get("caption_transparency",self.caption_transparency),sequence=self.caption_sequence,align=align,layout=self.layout,
                                       text_transparency=edit.get('caption_text_transparency',self.caption_text_transparency),badge=self.badge_color,caption_font=self.caption_font if caption_font is None else caption_font)
        shot=self.camera.get(index)
        camera=shot.filter() if shot else None
        bounds=getattr(self,'window_bounds',{}) if 'paired_window' in edit and self.layout.browser_padding else {}
        if self.cache:
            h=hashlib.sha256(self.version+Path(__file__).read_bytes())
            h.update(repr((index,title if self.captions else "",self.total,k,self.fps,self.args,self.draft,self.captions,edit.get("fade_in"),edit.get("fade_out"),camera,self.output_height,frames)).encode())
            if subtitle:
                h.update(Path(captions.__file__).read_bytes())
                h.update(align.encode())
                h.update(repr(self.caption_effects).encode())
            h.update(Path(__file__).with_name("camera.py").read_bytes())
            h.update(Path(polish.__file__).read_bytes())
            h.update(json.dumps([self.style,self.edits.get(index,{}).get('geometry')],sort_keys=True).encode())
            h.update(repr((self.layout,edit.get('desktop'),'paired_window' in edit)).encode())
            if edit.get('desktop'):
                h.update(Path(__file__).with_name('macdesk.py').read_bytes())
            h.update(Path(__file__).with_name("layout.py").read_bytes())
            if bounds:
                h.update(repr([(key,bounds.get(key.hex())) for key in sorted(unique)]).encode())
            if isinstance(subtitle,bytes):
                h.update(subtitle)
            else:
                h.update(Path(__file__).with_name("lower_third.py").read_bytes())
                for layer in vars(subtitle).values():
                    h.update(layer if isinstance(layer,bytes) else str(layer).encode())
            for at,bar in bars:
                h.update(str(at).encode())
                h.update(bar)
            for icon in self.icons.values():
                h.update(icon)
            cached=self.cache/(h.hexdigest()+'.mp4')
            if cached.exists():
                shutil.copyfile(cached,part)
                self.hits+=1
                return part
        original=len(frames)
        fade=min(round(self.caption_effects['caption_fade']*self.fps),original//4) if subtitle and (self.total>1 or self.caption_sequence) else 0
        clock=None
        if not polish.active(self.style,self.edits.get(index,{}).get('geometry')):
            frames,bars,shot,clock=compact(frames,bars,shot,fade)
        top=self.toolbar.top if hasattr(self,'toolbar') and not edit.get('native') else 0
        window=None
        page_size=None
        inset=top
        if self.layout.browser_padding and not self.output_height:
            _,_,ww,wh=self.layout.geometry(k)
            inset=round(top*wh/(2160*k))*2
            window=(ww,wh)
            page_size=(ww,wh-inset)
        source=(1920*k,1080*k if edit.get('native') else self.viewport['height'])
        shot,pane=editor_camera(shot,edit,page_size or source)
        camera=render_camera(None if pane else shot,*source,self.fps,page_size)
        if pane:
            left,top,right,bottom=pane
            camera+=(f',split[desk][code];[code]crop={right-left}:{bottom-top}:{left}:{top}'
                     +shot.filter().replace('--','+')+
                     f'[detail];[desk][detail]overlay={left}:{top}:shortest=1')
        # Send only changed JPEG backgrounds. setpts assigns their original
        # presentation times, fps repeats holds inside FFmpeg without JPEG decoding.
        stamps=[]
        data=[]
        previous=None
        for n,(key,_) in enumerate(frames):
            if key!=previous:
                stamps.append(n)
                data.append(unique[key])
                previous=key
        stamps.append(len(frames))
        data.append(data[-1])
        expr=frame_clock(stamps)
        cmd=['ffmpeg','-v','error','-y','-filter_complex_threads','2',
             '-threads','2','-f','image2pipe','-framerate',str(self.fps),'-vcodec','mjpeg','-i','pipe:0']
        filters=f"[0:v]setpts='{expr}',fps={self.fps},setsar=1,format=yuv420p"
        filters=polish.interaction(self,cmd,filters,work,index)
        if camera:
            filters+=camera
        if any(cursor for _,cursor in frames):
            frames=project_track(frames,shot,source,page_size or source,pane)
            track_input=cmd.count('-i')
            # Small transparent sprites travel independently of the full page.
            icons=polish.resize_icons(self.icons,self.style['cursor_size'])
            blank=bytes(144*144*4)
            # Keep only transitions. Long static holds should not grow the
            # FFmpeg expression beyond the operating system argument limit.
            points=[]
            for n,(_,cursor) in enumerate(frames):
                if cursor and (not points or cursor[:2]!=points[-1][1][:2]):
                    points.append((n,cursor))
            variants={}
            with (work/'track.rgba').open('wb') as raw:
                for _,cursor in frames:
                    if cursor:
                        x,y,kind=cursor
                        # YUV420 overlays use even coordinates. Shift inside the
                        # transparent tile to preserve one-pixel cursor changes.
                        key=(kind,x%2,y%2)
                        if key not in variants:
                            tile=Image.frombytes('RGBA',(144,144),icons[kind])
                            shifted=Image.new('RGBA',tile.size)
                            shifted.paste(tile,(x%2,y%2))
                            variants[key]=shifted.tobytes()
                        raw.write(variants[key])
                    else:
                        raw.seek(len(blank),1)
                raw.truncate(len(frames)*len(blank))
            cmd+=['-f','rawvideo','-pix_fmt','rgba','-s','144x144','-r',str(self.fps),'-i','track.rgba']
            filters+=(f"[bg];[bg][{track_input}:v]overlay=eval=frame:shortest=1:"
                      f"x='{position_expr(points,0)}':y='{position_expr(points,1)}'")
        if self.output_height:
            w,h=1920*k,self.output_height
            # Older projects reserved part of the viewport for a caption strip.
            # Cover the missing height without stretching the recorded page.
            if self.captions:
                filters+=(f',scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,'
                          f'crop={w}:{h},setsar=1')
            else:
                filters+=(f',scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,'
                          f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x111b30,setsar=1')
        filters=decorate(cmd,filters,work,bars,k,inset,window)
        track=None
        if bounds:
            scale=self.capture_scale
            full=((0,0,1920*scale-1,1080*scale-1),)
            times,boxes=[],[]
            for n,(key,_) in enumerate(frames):
                rects=bounds.get(key.hex(),full)
                if not boxes or rects!=boxes[-1]:
                    times.append(n)
                    boxes.append(rects)
            track=(times,boxes,self.fps,frame_clock,scale)
        filters=self.layout.place(cmd,filters,work,k,scaled=bool(window),desktop=tuple(edit.get('desktop',())),
                                  paired='paired_window' in edit,track=track)
        filters=captions.overlay(cmd,filters,work,index,subtitle,k,**self.caption_effects,caption_transparency=edit.get("caption_transparency",self.caption_transparency),
                                 duration=len(frames)/self.fps,total=self.total,fps=self.fps,align=align,top=top,layout=self.layout)

        if clock:
            filters+=f",setpts='{clock}',fps={self.fps}:eof_action=pass"
        fade_frames=min(round(.13*self.fps),original//4)
        if fade_frames and edit.get('fade_in'):
            filters+=f',fade=in:s=0:n={fade_frames}'
        if fade_frames and edit.get('fade_out'):
            filters+=f',fade=out:s={original-fade_frames}:n={fade_frames}'
        filters,extra=polish.titles(self,cmd,filters,work,index==1,index==self.total)
        if self.draft:
            filters+=',scale=1280:720:flags=bilinear'
        cmd+=['-filter_complex',filters,'-frames:v',str(original+extra),*self.args,
              '-video_track_timescale',str(self.fps*1000),str(part)]
        proc=subprocess.Popen(cmd,cwd=work,stdin=subprocess.PIPE,stderr=subprocess.PIPE,env=child_env())
        _,err=proc.communicate(b''.join(data))
        if proc.returncode:
            raise RuntimeError(err.decode()[-1600:])
        if self.cache:
            with tempfile.NamedTemporaryFile(dir=self.cache,delete=False) as dst:
                with part.open('rb') as src:
                    shutil.copyfileobj(src,dst)
            os.replace(dst.name,cached)
        self.encoder_s+=monotonic()-t
        return part

    def render(self,target):
        if __package__:
            from .mission import insert
        else:
            from mission import insert
        files=insert(self,[job.result() for job in self.parts])
        (self.root/'list.txt').write_text(''.join(f'file {p.name}\n' for p in files))
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-i','list.txt',
                        '-c','copy','-movflags','+faststart',str(target.resolve())],cwd=self.root,check=True,env=child_env())
        offset=polish.CARD_SECONDS*self.fps if self.style['intro'] else 0
        target.with_suffix('.cursor.json').write_text(json.dumps([(t+offset,*p) for t,*p in self.trace]))

    def abort(self):
        self.pool.shutdown(wait=True,cancel_futures=True)
