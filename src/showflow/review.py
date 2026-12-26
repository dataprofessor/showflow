"""Heuristic checks combining rendered samples with the recorded interaction track."""
from base64 import b64encode
from html import escape
from io import BytesIO
import json
from math import dist
import subprocess
if __package__:
    from .credentials import child_env
    from . import lesson
else:
    from credentials import child_env
    import lesson
from PIL import Image,ImageStat
if __package__:
    from .camera import view,project
    from .polish import CARD_SECONDS
else:
    from camera import view,project
    from polish import CARD_SECONDS


def observations(cap):
    fps=cap.fps
    tick=CARD_SECONDS*fps if cap.style['intro'] else 0
    previous=None
    scenes=[]
    for i in sorted(cap.edits):
        if i in getattr(cap,'switches',{}):
            tick+=cap.switches[i]
            previous=None
        edit=cap.edits[i]
        meta=edit.get('geometry',{})
        count=cap.lengths[i]
        event=min(count-1,round(meta.get('event',count/(2*fps))*fps/float(edit.get('speed',1))))
        shot=cap.camera.get(i)
        pos=cap.positions[i]
        notes=[]
        if meta.get('pause_mode')=='live' and getattr(cap,'live_extensions',{}).get(i,0)>.1:
            notes.append('Playback exceeds the live capture. The final frame is held.')
        if i>1 and edit.get("app_transition")=="mission-control":
            last=cap.edits[i-1]
            if "window_id" in edit and "window_id" in last:
                changed=edit["window_id"]!=last["window_id"]
                expanding = (edit.get("expanded_from")==last["window_id"] and
                             last.get("paired_window")==edit["window_id"])
                if (changed and not expanding)!=bool(edit.get("switch_in")):
                    notes.append("Transition does not match window identity")
                if not changed and i in getattr(cap,"switches",{}):
                    notes.append("Unexpected window transition")
        if not cap.captions and getattr(cap,"voice_ends",{}).get(i,0)>count/fps+.04:
            notes.append("Narration continues past the scene")
        if edit.get('switch_in') and i not in getattr(cap,'switches',{}):
            notes.append('Missing window transition')
        if any(t/float(edit.get('speed',1))>=count/fps for t,_ in edit.get('keystrokes',[])):
            notes.append('Keystroke outside scene')
        if meta.get('wrong_panel'):
            notes.append('Pointer outside the intended scroll panel')
        if meta.get('expected') and meta.get('shape') and meta['shape']!=meta['expected']:
            notes.append('Cursor differs from the CSS cursor')
        if 'before' in meta and dist(meta['before'],meta['element'])>.06:
            notes.append('Target shifted during approach')
        if meta.get('clipped'):
            notes.append('Target text may be truncated')
        if meta.get('settled') is False:
            notes.append('Page did not settle within the observation window')
        if meta.get('busy'):
            notes.append('A loading indicator remained visible after the action')
        for n in range(count):
            z,(a,b)=view(shot,n)
            state=(z,a*(1-z),b*(1-z))
            if previous and dist(previous,state)>.035 and 'Abrupt camera change' not in notes:
                notes.append('Abrupt camera change')
            previous=state
        if 'box' in meta and not meta.get('overview'):
            x,y,w,h=project(meta['box'],shot,event)
            if min(x,y)<-.01 or max(x+w,y+h)>1.01:
                notes.append('Interaction target extends beyond the visible page')
            if cap.captions and cap.layout.caption_position=='overlay':
                depth=cap.caption_depth() if getattr(cap,'caption_sequence',None) else .12
                if (y<depth if pos.startswith('top') else y+h>1-depth):
                    notes.append('Possible caption overlap with the interaction target')
        sequence=getattr(cap,'caption_sequence',None)
        if sequence:
            layout=sequence.diagnostics.get(i,{})
            notes.extend(layout.get('issues',[]))
            if layout and (layout['width'],layout['height'])!=(sequence.width,sequence.height):
                notes.append('Inconsistent caption dimensions')
        if cap.captions and edit.get('caption'):
            notes.extend(lesson.issues(edit,count/fps,getattr(cap,'voice_ends',{}).get(i)))
        scenes.append(dict(scene=i,start=tick/fps,end=(tick+count)/fps,time=(tick+event)/fps,
                           position=pos,role=meta.get('role','unknown'),issues=notes))
        tick+=count
    trace=getattr(cap,'trace',[])
    for (n,x,y,_),(m,u,v,_) in zip(trace,trace[1:]):
        if m-n==1 and dist((x,y),(u,v))>cap.viewport['width']*.16:
            time=m/fps+scenes[0]['start']
            for row in scenes:
                if row['start']<=time<row['end'] and 'Large pointer jump' not in row['issues']:
                    row['issues'].append('Large pointer jump')
    return scenes


def frame_issue(gray,previous):
    """Detect near-black output and large inter-frame changes on a small luma grid."""
    from PIL import ImageChops
    if gray.getextrema()[1]<12:
        return 'Black frame'
    if previous is not None:
        delta=ImageStat.Stat(ImageChops.difference(gray,previous))
        if delta.mean[0]>48:
            return 'Abrupt visual change'
    if gray.getextrema()[0] > 248:
        return 'Blank white frame'
    return None


def timing_gaps(path,fps):
    # Sort presentation times because encoders can reorder B frames.
    data=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','packet=pts_time','-of','csv=p=0',str(path)],text=True,env=child_env())
    times=sorted(float(s.split(',')[0]) for s in data.splitlines() if s and not s.startswith('N/A'))
    return [i for i in range(1,len(times)) if abs((times[i]-times[i-1])*fps-1)>.1]


def content_region(gray, role):
    # Blank files still have a visible explorer, gutter and editor tab.
    bounds = (.015, .05, .82, .83) if role == "editor" else (.20, .16, .82, .83)
    return gray.crop(tuple(round(v * gray.size[i % 2]) for i, v in enumerate(bounds)))


def inspect(cap,path):
    scenes=observations(cap)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=nb_frames,width,height','-of','json',str(path)],env=child_env()))['streams'][0]
    expected=sum(cap.lengths.values())+cap.title_frames()+sum(getattr(cap,'switches',{}).values())
    if abs(int(probe.get('nb_frames',0))-expected)>1:
        scenes[-1]['issues'].append('Video frame count differs from timeline')
    w,h=768,432
    left,pad,bw,bh=cap.layout.geometry(1)
    top=cap.toolbar.top/cap.scale
    # Remove letterboxing on vertical exports before normalizing the sample.
    page=(round(left*.4),round((pad+top*bh/1080)*.4),round((left+bw)*.4),round((pad+bh)*.4))
    browser_page=page
    desktop_page=(page[0],round(pad*.4),*page[2:])
    crop='crop=iw:trunc(iw*9/32)*2,' if probe['height']>probe['width'] else ''
    samples={}
    count=0
    previous=None
    alerts=[]
    gaps=set(timing_gaps(path,cap.fps))
    checked=0
    # Decode a bounded stream of thumbnails even on long recordings.
    cmd=['ffmpeg','-v','error','-threads','2','-i',str(path),'-vf',
         f'{crop}scale={w}:{h}:flags=bilinear','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,env=child_env()) as proc:
        while True:
            data=proc.stdout.read(w*h*3)
            if not data:
                break
            n=checked
            checked+=1
            t=n/cap.fps
            row=next((s for s in scenes if s['start']<=t<s['end']),None)
            im=Image.frombytes('RGB',(w,h),data)
            grid=im.crop(desktop_page).convert('L').resize((128,72),Image.Resampling.BOX)
            issue=frame_issue(grid,previous)
            previous=grid
            owner=row or next((s for s in scenes if s['start']>=t),scenes[-1])
            edit=cap.edits[owner['scene']]
            intentional=row and ((edit.get('fade_in') and t-row['start']<.15) or
                                 (edit.get('fade_out') and row['end']-t<.15))
            if issue and (intentional or (issue=='Abrupt visual change' and row and
                    edit.get('app_transition')=='cut' and t-row['start']<1/cap.fps)):
                issue=None
            if n in gaps:
                issue='Irregular presentation timestamp'
            if issue:
                alerts.append(dict(frame=n,time=round(t,4),issue=issue))
                if issue not in owner['issues']:
                    owner['issues'].append(issue)
            if not row or (n%(cap.fps//2) and row['scene'] in samples):
                continue
            count+=1
            key=row['scene']
            page=desktop_page if cap.edits[key].get('native') else browser_page
            gray=im.crop(page).convert('L')
            core=content_region(gray, row['role'])
            if row['role']=='terminal' and (t>=row['time'] or cap.edits[key].get('terminal_mode')=='standalone'):
                box=project(cap.edits[key]['geometry']['box'],cap.camera.get(key),round((t-row['start'])*cap.fps))
                x,y,bw,bh=box
                core=gray.crop((round(gray.width*x)+3,round(gray.height*y)+3,
                                round(gray.width*(x+bw))-3,round(gray.height*(y+bh))-3))
            # Deliberately faded frames at app switches contain little detail.
            edit=cap.edits[key]
            transitioning=((edit.get('fade_in') and t-row['start']<.14) or
                           (edit.get('fade_out') and row['end']-t<.14))
            # An idle terminal can have a tiny, high-contrast prompt in a dark panel.
            sparse_prompt=row['role']=='terminal' and core.getextrema()[1]-core.getextrema()[0]>45
            if not transitioning and not sparse_prompt and ImageStat.Stat(core).stddev[0]<3 and 'Nearly blank page or loading screen' not in row['issues']:
                row['issues'].append('Nearly blank page or loading screen')
                row['time']=t
            if key not in samples or abs(t-row['time'])<abs(samples[key][0]-row['time']):
                samples[key]=(t,im)
        if proc.wait():
            raise RuntimeError('Could not decode review frames')
    cards=[]
    for row in scenes:
        i=row['scene']
        if i not in samples:
            row['issues'].append('Scene too short to sample')
            continue
        t,im=samples[i]
        if getattr(cap,"check_secrets",False):
            if __package__:
                from .privacy import suspected
            else:
                from privacy import suspected
            if suspected(im):
                row["issues"].append("Possible credential in sampled frame")
        page=desktop_page if cap.edits[i].get('native') else browser_page
        if cap.captions and cap.layout.caption_position=='overlay' and row['start']+.2<t<row['end']-.2:
            y=page[1]+21 if row['position'].startswith('top') else page[3]-21
            x=page[0]+67 if row['position'].endswith('left') else page[2]-67 if row['position'].endswith('right') else w//2
            seq=getattr(cap,'caption_sequence',None)
            if seq:
                top=row['position'].startswith('top')
                edge=page[1] if top else page[3]
                y=edge+(1 if top else -1)*round((48+seq.height/2)*.4)
                half=round(seq.height*.2)
                width=seq.width*.4
                left=(w-width)/2
                if row['position'].endswith('left'):
                    left=min(page[0]+48*.4,left)
                elif row['position'].endswith('right'):
                    left=max(page[2]-48*.4-width,left)
                band=im.crop((round(left+(seq.rail+seq.design.padding)*.4),y-half+3,
                              round(left+width-seq.design.padding*.4),y+half-3)).convert('L')
            else:
                band=im.crop((x-50,y-6,x+50,y+6)).convert('L')
            lo,hi=band.getextrema()
            if hi-lo<78:
                row['issues'].append('Possible low caption contrast')
        buf=BytesIO()
        im.save(buf,'JPEG',quality=87)
        image=b64encode(buf.getvalue()).decode()
        notes=escape(' · '.join(row['issues']) or 'No flags')
        cards.append(f'<article><img src="data:image/jpeg;base64,{image}"><h2>Step {i} · {t:.1f}s</h2><p>{notes}</p></article>')
    flags=sum(len(r['issues']) for r in scenes)
    result=dict(video=path.name,frames=probe,frames_checked=checked,alerts=alerts,samples=count,flags=flags,scenes=scenes)
    path.with_suffix('.qa.json').write_text(json.dumps(result,indent=2))
    html="""<!doctype html><meta charset=utf-8><title>Recording review</title>
<style>body{background:#101621;color:white;font:16px system-ui;max-width:1250px;margin:4% auto;padding:2%}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(480px,100%),1fr));gap:20px}
article{background:#1c2636;border-radius:12px;overflow:hidden}img{width:100%}h2,p{margin:15px}h2{font-size:18px;color:#85bffc}</style>"""
    path.with_suffix('.qa.html').write_text(html+f'<h1>{escape(path.stem)} · Recording review</h1>'
        f'<p>{checked} frames checked · {count} detailed samples · {flags} potential issues. '
        'Every frame is screened for blackouts, large visual changes and timing gaps. '
        'Caption and target checks use scene samples.</p>'
        +''.join(f'<p>{a["time"]:.3f}s · {escape(a["issue"])}</p>' for a in alerts[:40])+'<main>'+''.join(cards)+'</main>')
    return flags
