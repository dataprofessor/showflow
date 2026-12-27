"""Caption timing, reading budgets and text tracks on the final video clock."""
from html import escape
import json
import math
from pathlib import Path
import subprocess
import warnings

if __package__:
    from .caption_content import plain
    from .credentials import child_env
    from .privacy import scrub
    from .repair import reading_time
else:
    from caption_content import plain
    from credentials import child_env
    from privacy import scrub
    from repair import reading_time


def formats(names):
    names = (names,) if isinstance(names,str) else tuple(names)
    if set(names)-{'srt','vtt'}:
        raise ValueError("Choose srt and/or vtt subtitles")
    return tuple(dict.fromkeys(names))


def stamp(seconds, kind):
    seconds, ms = divmod(round(seconds*1000),1000)
    hours, rem = divmod(seconds,3600)
    minutes, seconds = divmod(rem,60)
    separator = ',' if kind=='srt' else '.'
    return f'{hours:02}:{minutes:02}:{seconds:02}{separator}{ms:03}'


def write_tracks(target, names, rows, timing):
    paths = []
    for kind in formats(names):
        blocks = ['WEBVTT'] if kind=='vtt' else []
        number = 0
        for row, times in zip(rows,timing,strict=True):
            caption = plain(row.get('caption','')).strip()
            if not caption:
                continue
            number += 1
            text = escape(scrub(caption).replace('`',''),quote=False)
            start,end = (stamp(times[key],kind) for key in ('start','end'))
            blocks.append(f'{number}\n{start} --> {end}\n{text}')
        path = target.with_suffix('.'+kind)
        with path.open('x',encoding='utf-8') as file:
            file.write('\n\n'.join(blocks)+'\n\n')
        paths.append(path.name)
    return paths


def check_tracks(target, names):
    for kind in formats(names):
        if target.with_suffix('.'+kind).exists():
            raise FileExistsError(target.with_suffix('.'+kind))


def changes(source, duration, count):
    """Detect distinct cuts on a small grayscale stream. Never infer actions or words."""
    if count==1:
        return [0.]
    cmd=['ffmpeg','-v','error','-i',str(source),'-vf','fps=5,scale=96:54',
         '-an','-pix_fmt','gray','-f','rawvideo','-']
    previous = None
    scores = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE,env=child_env()) as proc:
        i=0
        while frame:=proc.stdout.read(96*54):
            if previous and len(frame)==len(previous) and .8<i/5<duration-.8:
                diff=sum(abs(a-b) for a,b in zip(frame,previous))/len(frame)
                if diff>5:
                    scores.append((diff,i/5))
            previous=frame
            i+=1
        if proc.wait():
            raise ValueError("Could not inspect the video for scene changes")
    cuts=[]
    for _,t in sorted(scores,reverse=True):
        if all(abs(t-prev)>=1 for prev in cuts):
            cuts.append(t)
            if len(cuts)>=count:
                break
    return [0.,*sorted(cuts)] if len(cuts)==count-1 else None


def automatic(source, rows, duration, evidence=None):
    if any('start' in r for r in rows):
        raise ValueError("Use manual timing for explicit starts")
    rows=[r if 'caption' in r else {'caption':r} for r in rows]
    weights=[reading_time(r['caption'],'natural') for r in rows]
    if evidence is not None:
        data=json.loads(Path(evidence).read_text()) if isinstance(evidence,(str,Path)) else evidence
        if not isinstance(data,dict):
            raise ValueError('Provide an export report or a starts list in a JSON object')
        if 'scene_timing' in data:
            if not isinstance(data['scene_timing'],list) or not all(
                    isinstance(scene,dict) and 'start' in scene for scene in data['scene_timing']):
                raise ValueError("Invalid scene timing evidence")
            starts=[scene['start'] for scene in data['scene_timing']]
            if 'frames' in data and abs(data['frames']/data['fps']-duration)>.1:
                raise ValueError("Timing evidence has a different video duration")
            method='project'
        else:
            starts=data.get('starts',[])
            method='supplied'
        if not isinstance(starts,list) or len(starts)!=len(rows):
            raise ValueError("Expected one time per caption")
    else:
        starts=changes(source,duration,len(rows))
        method='visual cuts'
        if not starts:
            from itertools import accumulate
            total=sum(weights)
            starts=[round(duration*(weight/total),6) for weight in accumulate(weights,initial=0)][:-1]
            method='reading time'
        if len(rows)>1:
            warnings.warn(f"Estimated starts from {method}. Review the timing report before sharing.",stacklevel=3)
    return [dict(r,start=t) for r,t in zip(rows,starts)],method


def sync_mode(edit, default):
    mode=edit.get('sync',default)
    if mode!='auto':
        return mode
    geometry=edit.get('geometry',{})
    stages=edit.get('stage') or ()
    if 'result' in stages or geometry.get('busy'):
        return 'settled'
    action=edit.get('action') or geometry.get('action')
    if action in ('type','select','edit','code_selection','command','append_code'):
        return 'action'
    if 'why' in stages or 'problem' in stages:
        return 'scene'
    return 'settled'


def sync_scene(frames, clip, edit, fps, sync, pacing, visible, rate, fade, breathing_room=.28):
    """Align speech to the recorded action or its settled result without replay."""
    automatic=edit.get('sync',sync)=='auto'
    sync=sync_mode(edit,sync)
    if sync not in ('scene','action','settled'):
        raise ValueError('Choose scene, action or settled sync')
    if clip and 'cue_s' in edit:
        event=edit['geometry']['selection_at']/float(edit.get('speed',1))
        clip=(max(0,event-edit['cue_s']),clip[1])
    elif sync!='scene' and clip:
        offset,pcm=clip
        geometry=edit.get('geometry',{})
        event=geometry.get('event',0)
        if sync=='settled':
            event=geometry.get('settled_at',event)
        event=event/float(edit.get('speed',1))
        clip=(max(offset,min(event,len(frames)/fps)),pcm)
    minimum=0
    if visible and edit.get('caption') and (pacing in ('reading','adaptive') or sync!='scene'):
        minimum=reading_time(edit['caption'],'natural')+2*fade
    if clip:
        minimum=max(minimum,clip[0]+clip[1].stat().st_size/(2*rate)+max(breathing_room,fade))
    if pacing=='adaptive':
        geometry=edit.get('geometry',{})
        if (automatic or geometry.get('auto_hold')) and not edit.get('explicit_hold') and not edit.get('hold'):
            # Leave a readable result before a switch, even if speech ends early.
            reading=1.5 if edit.get('switch_out') or edit.get('fade_out') else .85
            anchor=geometry.get('settled_at',geometry.get('event',0))/float(edit.get('speed',1))
            if automatic:
                if geometry.get('role') in ('code','table','chart','editor') or 'result' in (edit.get('stage') or ()):
                    reading=max(reading,1.8)
                if visible and edit.get('caption') and sync=='settled':
                    reading=max(reading,reading_time(edit['caption'],'natural')+fade)
                if clip:
                    minimum=max(minimum,clip[0]+clip[1].stat().st_size/(2*rate)+.6)
            minimum=max(minimum,anchor+reading)
    pause=edit.get("teaching_pause",0)
    if pause:
        anchor=edit.get("geometry",{}).get("settled_at",0)/float(edit.get("speed",1))
        if clip and edit.get("wait_for_viewer"):
            anchor=max(anchor,clip[0]+clip[1].stat().st_size/(2*rate))
        minimum=max(minimum,anchor+pause)
    if minimum:
        frames.extend([frames[-1]]*max(0,math.ceil(minimum*fps)-len(frames)))
    return clip


def issues(row, seconds, speech_end=None):
    text=row.get('caption','')
    if text and reading_time(text,'natural')>seconds+.15:
        yield 'Short reading time'
    if speech_end is not None and speech_end>seconds+.04:
        yield 'Narration extends beyond caption'
