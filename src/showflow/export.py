"""Render a saved project locally. Hosted speech requires an explicit provider."""
if __package__:
    from . import keysound
    from . import narration
    from . import polish
else:
    import keysound
    import narration
    import polish
import argparse
import hashlib
import json
import re
import subprocess
if __package__:
    from .credentials import child_env
else:
    from credentials import child_env
import tempfile
from pathlib import Path
from types import SimpleNamespace
from io import BytesIO
from time import monotonic

from PIL import Image
if __package__:
    from .pipeline import Pipeline
    from .camera import plan_shots, tracking_edit
else:
    from pipeline import Pipeline
    from camera import plan_shots, tracking_edit
if __package__:
    from .layout import add_layout_flags, paired_wallpaper, replace_wallpaper
    from .captions import check_fonts, DEFAULT_FONT, font_name, DEFAULT_ALIGN, DEFAULT_TRANSPARENCY, add_caption_flags
else:
    from layout import add_layout_flags, paired_wallpaper, replace_wallpaper
    from captions import check_fonts, DEFAULT_FONT, font_name, DEFAULT_ALIGN, DEFAULT_TRANSPARENCY, add_caption_flags


def retime(scene, edit, fps):
    speed=float(edit.get('speed',1))
    hold=float(edit.get('hold',0))
    if not .25<=speed<=4 or not 0<=hold<=60:
        raise ValueError('Use speed 0.25–4 and hold 0–60 seconds')
    frames=[]
    for count,key,cursor in scene['runs']:
        frames.extend([(bytes.fromhex(key),tuple(cursor) if cursor else None)]*count)
    duration=max(1,round(len(frames)/speed))
    out=[frames[min(len(frames)-1,int(i*speed))] for i in range(duration)]
    out.extend([frames[-1]]*round(hold*fps))
    bars=[(round(at/speed),key) for at,key in scene['bars'] if round(at/speed)<duration]
    if edit.get("reuse"):
        return [out[-1]]*fps, ([(0,bars[-1][1])] if bars else [])
    lead=edit.get("lead_frames",0)
    if lead:
        out[:0]=[out[0]]*lead
        bars=[(at+lead if at else 0,key) for at,key in bars]
    return out,bars


def export(root,target,*,kokoro_voice=None,tts=None,voice=None,tts_model=None,voice_script=None,voice_model=None,voice_rate=1,voice_volume=1,keyboard_volume=None,timeline=None,app_transition=None,dock_style=None,qa=None,background_image=None,clicks=None,spotlight=None,shortcuts=None,watermark=None,intro=None,outro=None,cursor_size=None,draft=False,workers=1,captions=None,caption_theme=None,subtitles=(),sync="scene",breathing_room=.28,caption_style=None,caption_design=None,caption_text_transparency=None,caption_transparency=None,caption_blur=None,caption_fade=None,badge_color=None,caption_font=None,caption_align=None,cursor=None,frame=True,camera=None,
           browser_padding=None,background=None,background_theme=None,caption_position=None,
           resolution='source',pacing='original',encoder='auto',profile='balanced',speech_options=None,preflight=False,output_fps=None,_review=None,_planned=None,word_captions=False,
           auto_correct=False,max_retries=2,repair_pace='natural'):
    start=monotonic()
    if __package__:
        from . import lesson
        from .themes import themed
    else:
        import lesson
        from themes import themed
    if __package__:
        from . import repair
    else:
        import repair
    if type(auto_correct) is not bool or type(max_retries) is not int or not 0<=max_retries<=3:
        raise ValueError("Use a boolean auto_correct and 0–3 retries")
    if repair_pace not in repair.PACES:
        raise ValueError("Invalid repair pace")
    subtitles=lesson.formats(subtitles)
    if sync not in ('scene','action','settled','auto'):
        raise ValueError("Choose auto, scene, action or settled sync")
    if isinstance(breathing_room,bool) or not 0<=breathing_room<=10:
        raise ValueError('Use 0–10 seconds of breathing room')
    if workers=='auto':
        import os
        cpus=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else os.cpu_count() or 1
        workers=2 if cpus>=8 else 1
    if workers not in (1,2):
        raise ValueError('Choose auto, 1 or 2 workers')
    if caption_theme:
        defaults=themed(dict(caption_theme=caption_theme))
        caption_style=caption_style or defaults['caption_style']
        caption_font=caption_font or defaults['caption_font']
        caption_design={**defaults['caption_design'], **(caption_design or {})}
    info=json.loads((root/'project.json').read_text())
    if qa is None:
        qa=info.get('qa',False)
    if auto_correct and not qa:
        qa=True
    if info['version']!=1:
        raise ValueError('Unsupported capture version')
    edits=json.loads((timeline or root/'timeline.json').read_text())
    edits=[e for e in edits if e.get('enabled',True)]
    if not edits:
        raise ValueError('No enabled scenes')
    if __package__:
        from .mission import configure, check_dock
    else:
        from mission import configure, check_dock
    if dock_style is not None:
        check_dock(dock_style)
    if info.get("teaching",{}).get("grounding")=="strict":
        from .teaching import Teaching
        teaching=Teaching(**info["teaching"])
        for edit in edits:
            teaching._check_sources(info.get("teaching_refs",{}).get(str(edit["scene"])))
        if teaching.verify_result and not any("result" in e.get("stage",[]) and
                info.get("teaching_evidence",{}).get(str(e["scene"])) and not e.get("reuse") for e in edits):
            raise ValueError("Keep a verified result in the lesson")
    for idx,edit in enumerate(edits):
        if dock_style is not None:
            edit['dock_style']=dock_style
        if edit.get('surface') and (app_transition or 'app_transition' in edit):
            configure(edit,edits,idx,app_transition or edit['app_transition'])
    def load(key,ext):
        if not re.fullmatch('[0-9a-f]{64}',key):
            raise ValueError('Invalid asset name')
        data=(root/'capture'/(key+ext)).read_bytes()
        if hashlib.sha256(data).hexdigest()!=key:
            raise ValueError('Corrupt capture asset')
        return data

    fps,k=info['fps'],info['scale']
    divisor=1
    stride=1
    if draft:
        divisor=k
        stride=fps//30
        k,fps,resolution,profile=1,30,'720p','fast'
    elif resolution in ('1080p','720p'):
        divisor,k=k,1
    if pacing not in narration.PACING:
        raise ValueError('Choose original, adaptive, compact or reading pacing')
    cursor=cursor or info['cursor']
    if not info['layered'] and cursor!=info['cursor']:
        raise ValueError('Classic capture has a baked-in cursor')
    if target.suffix.lower()!='.mp4':
        raise ValueError('Output must be an MP4')
    if resolution not in ('source','720p','1080p','vertical') or profile not in ('balanced','quality','fast'):
        raise ValueError('Invalid export resolution or profile')
    if output_fps not in (None,30,60):
        raise ValueError('Choose 30 or 60 fps')
    for edit in edits:
        if type(edit['scene']) is not int or not 1<=edit['scene']<=len(info['scenes']):
            raise ValueError('Scene outside project')
        if not .25<=float(edit.get('speed',1))<=4 or not 0<=float(edit.get('hold',0))<=60:
            raise ValueError('Invalid scene timing')
        if 'caption_font' in edit:
            font_name(edit['caption_font'])
    if captions=='narration':
        saved_script=root/'narration.json'
        narration.caption_script(voice_script or (saved_script if saved_script.is_file() else None),edits)
        captions=True
    if (captions if captions is not None else info.get("captions")):
        check_fonts({caption_font or e.get('caption_font',info.get('caption_font',DEFAULT_FONT))
                     for e in edits if e.get('caption')})
    if not preflight:
        if auto_correct:
            for suffix in ('.mp4','.export.json','.qa.json','.qa.html','.corrections.json','.cursor.json'):
                path=target.with_suffix(suffix)
                if path.exists() or path.is_symlink():
                    raise FileExistsError(path)
        lesson.check_tracks(target,subtitles)
        target.parent.mkdir(parents=True,exist_ok=True)
    if word_captions and (not _planned or not all(line.words for line in _planned.values())):
        raise ValueError('Record with narration=True, word_timing=True and export from the same recorder')
    if word_captions and (info.get('captions') if captions is None else captions):
        raise ValueError('Use captions=False with word_captions to avoid overlap')
    speech=dict(requests=0,characters=0,max_requests=0,max_characters=0)
    with tempfile.TemporaryDirectory() as tmp:
        level=keysound.volume(voice_volume)
        if _planned is not None and level and not preflight:
            from .voice_plan import materialize
            clips=materialize(_planned,edits,tmp,speech)
            speech['provider']=tts
        else:
            clips=narration.prepare(voice_script,edits,len(info['scenes']),tmp,voice_model,voice_rate,tts=tts,voice=voice,tts_model=tts_model,kokoro_voice=kokoro_voice,stats=speech,dry_run=preflight,**(speech_options or {})) if level and voice_script else {}
        if preflight:
            speech['pacing'] = pacing
            speech['captured_holds_s'] = [
                e.get('geometry',{}).get('auto_hold') for e in edits]
            return speech
        speech['seconds']=round(monotonic()-start,3)
        plan=dict(draft=resolution=='720p',workers=workers,steps=edits,cache_dir=root/'cache',encoder=encoder,render_profile=profile,
                  caption_font=info.get('caption_font',DEFAULT_FONT) if caption_font is None else caption_font,
                  caption_align=info.get('caption_align',DEFAULT_ALIGN) if caption_align is None else caption_align,
                  caption_transparency=(info.get('caption_transparency',DEFAULT_TRANSPARENCY)
                                        if caption_transparency is None else caption_transparency),
                  captions=info['captions'] if captions is None else captions)
        for key,value in dict(caption_text_transparency=caption_text_transparency,caption_blur=caption_blur,caption_fade=caption_fade,badge_color=badge_color,browser_padding=browser_padding,background=background,
                              caption_position=caption_position).items():
            if value is not None or key in info:
                plan[key]=info[key] if value is None else value
        if background_theme is not None:
            plan["background_theme"] = background_theme
        elif background is None and not background_image and "background_theme" in info:
            plan["background_theme"] = info["background_theme"]
        if background_image:
            plan.pop("background", None)
        saved=info.get('caption_style','compact')
        plan['caption_style']=saved if caption_style is None else caption_style
        if caption_design is not None and not isinstance(caption_design,dict):
            raise ValueError('Use a JSON object for caption_design')
        plan['caption_design']={**({} if caption_theme else info.get('caption_design',{})), **(caption_design or {})}
        plan['_override_font']=caption_font is not None
        if plan['caption_style']!=saved:
            if caption_transparency is None:
                plan.pop('caption_transparency')
            if caption_text_transparency is None:
                plan.pop('caption_text_transparency',None)
        overrides=dict(clicks=clicks,spotlight=spotlight,shortcuts=shortcuts,watermark=watermark,
                       intro=intro,outro=outro,cursor_size=cursor_size)
        for key,value in overrides.items():
            plan[key]=info.get('style',{}).get(key) if value is None else value
        if not background_image and background is None and info.get('art'):
            if __package__:
                from .layout import register
            else:
                from layout import register
            plan['background']=register(load(info['art'],'.png'))
        if background_image:
            plan['background_image']=background_image
        def render_pass(target, edits, tmp, clips, camera):
            pass_start=monotonic()
            plan=dict(base_plan,steps=edits)
            cap=Pipeline(tmp,k,fps,plan,False)
            try:
                top=info['top']//divisor if frame else 0
                cap.toolbar=SimpleNamespace(top=top, os=info.get("os"))
                cap.viewport['height']=info['height']//divisor
                height=1080*k-top
                if height!=cap.viewport['height']:
                    cap.output_height=height
                cap.icons={}
                if info['layered'] and cursor!='none':
                    for name,key in info['sprites'][cursor].items():
                        with Image.open(BytesIO(load(key,'.png'))) as im:
                            sprite=im.convert('RGBA')
                            if divisor==2:
                                sprite=sprite.resize((72,72),Image.Resampling.LANCZOS)
                                canvas=Image.new('RGBA',(144,144))
                                canvas.paste(sprite,(30,30))
                                sprite=canvas
                            cap.icons[name]=sprite.tobytes()
                scenes=[]
                elapsed=0
                timing=[]
                for edit in edits:
                    n=edit['scene']
                    if not 1<=n<=len(info['scenes']):
                        raise ValueError('Scene outside project')
                    frames,bars=retime(info['scenes'][n-1],edit,info['fps'])
                    clip=clips.get(len(scenes)+1)
                    before=len(frames)
                    removed=narration.trim_pause(frames,bars,edit,info['fps'],pacing,bool(clip))
                    clip=lesson.sync_scene(frames,clip,edit,info['fps'],sync,pacing,cap.captions,
                                           narration.RATE,cap.caption_effects['caption_fade'],breathing_room)
                    if edit.get("cut_frames"):
                        cut=edit["cut_frames"]
                        frames=(frames[:cut]+[frames[-1]]*max(0,cut-len(frames)))
                        bars=[b for b in bars if b[0]<cut]
                    if clip:
                        clips[len(scenes)+1]=clip
                    corrections=[]
                    if len(frames)<before:
                        corrections.append('trimmed static tail')
                    if len(frames)>before:
                        corrections.append('extended result hold')
                    timing.append(dict(scene=n,voice_id=edit.get("voice_id",n),corrections=corrections, original_s=before/info['fps'], final_s=len(frames)/info['fps'],
                                       trimmed_s=removed/info['fps'], extended_s=(len(frames)-before+removed)/info['fps'],
                                       pause_mode=edit.get('geometry',{}).get('pause_mode','static'),
                                       cue_s=edit.get('cue_s'),selection_s=edit.get('geometry',{}).get('selection_at'),
                                       sync=lesson.sync_mode(edit,sync),voice_start_s=clip[0] if clip else None,
                                       speech_s=clip[1].stat().st_size/(2*narration.RATE) if clip else 0))
                    if draft or divisor==2:
                        # Carry fractional output frames across cuts to avoid timing drift.
                        offset=(-elapsed)%stride
                        elapsed+=len(frames)
                        selected=frames[offset::stride] or frames[-1:]
                        frames=[(key,(round(pos[0]/divisor),round(pos[1]/divisor),pos[2]) if pos else None)
                                for key,pos in selected]
                        bars=[((at-offset+stride-1)//stride,key) for at,key in bars
                              if at<=offset+(len(frames)-1)*stride]
                    scenes.append((frames,bars))
                if camera=='smart' or (camera is None and any(e.get('camera')=='smart' for e in edits)):
                    prior=None
                    for i,(frames,_) in enumerate(scenes):
                        if camera is None and edits[i].get('camera')!='smart':
                            prior=None
                            continue
                        viewport=dict(cap.viewport,height=1080*k) if edits[i].get('native') else cap.viewport
                        edits[i]=tracking_edit(edits[i],frames,fps,viewport,prior)
                        edits[i]['camera']=min(edits[i]['camera'],edits[i].get('max_zoom',3))
                        if pacing=='adaptive' and edits[i]['camera']>1:
                            change=edits[i].get('switch_in') or edits[i].get('fade_in')
                            entering=not prior or change or prior.target==1
                            leaving=i==len(scenes)-1 or edits[i].get('switch_out') or edits[i].get('fade_out')
                            if entering and leaving and len(frames)<2.5*fps:
                                edits[i]['camera']=1
                                timing[i]['corrections'].append('suppressed short zoom')
                        prior=SimpleNamespace(focus=edits[i].get('focus',(.5,.4)),target=edits[i]['camera'])
                    camera=None
                cap.camera=plan_shots(edits,[len(frames) for frames,_ in scenes],fps,camera)
                fonts=[font_name(e.get('caption_font',cap.caption_font) if caption_font is None else caption_font)
                       for e in edits]
                bounds = info.get("window_bounds", {})
                cap.window_bounds=bounds
                cap.capture_scale=info["scale"]
                canvas = None
                if bounds and (background is not None or background_image or
                               background_theme is not None or browser_padding is not None):
                    canvas = paired_wallpaper(cap.layout, info["scale"])
                tick=0
                for index,(edit,(frames,bars)) in enumerate(zip(edits,scenes),1):
                    if cursor=='none':
                        frames=[(key,None) for key,_ in frames]
                    for i,(_,pos) in enumerate(frames):
                        if pos:
                            cap.trace.append((tick+i,*pos))
                    tick+=len(frames)
                    data={key:load(key.hex(),'.jpg') for key in {k for k,_ in frames}}
                    if canvas is not None:
                        for key in data:
                            if key.hex() in bounds:
                                data[key] = replace_wallpaper(data[key], canvas, bounds[key.hex()], info["scale"])
                    bars=[(at,load(key,'.png')) for at,key in bars] if top else []
                    if divisor==2:
                        def shrink(data,fmt):
                            with Image.open(BytesIO(data)) as im:
                                size=(im.width//2,im.height//2)
                                im.draft('RGB',size)
                                buf=BytesIO()
                                im.resize(size).save(buf,fmt,quality=93)
                                return buf.getvalue()
                        data={key:shrink(img,'JPEG') for key,img in data.items()}
                        bars=[(at,shrink(img,'PNG')) for at,img in bars]
                    cap.prepare(index,edit,len(frames))
                    cap.parts.append(cap.pool.submit(cap.encode,index,edit.get('caption',''),frames,data,bars,fonts[index-1]))
                    if len(cap.parts)>=workers:
                        cap.parts[-workers].result()
                if (not output_fps or output_fps==fps) and resolution!='vertical':
                    cap.render(target)
                else:
                    master=Path(tmp)/'source.mp4'
                    cap.render(master)
                    size={'source':f'{1920*k}:{1080*k}','720p':'1280:720','1080p':'1920:1080','vertical':'1080:1920'}[resolution]
                    filt=f'scale={size}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={size}:(ow-iw)/2:(oh-ih)/2:color=0x111b30'
                    if output_fps:
                        filt+=f',fps={output_fps}'
                    subprocess.run(['ffmpeg','-v','error','-y','-i',str(master),'-vf',filt,'-c:v','libx264',
                                    '-preset','veryfast','-crf','16','-threads','4','-movflags','+faststart',str(target.resolve())],check=True,env=child_env())
                keyboard=info.get('keyboard_volume',keysound.DEFAULT) if keyboard_volume is None else keyboard_volume
                starts = keysound.scene_starts(cap)
                for i, row in enumerate(timing, 1):
                    row.update(start=starts[i], end=starts[i] + cap.lengths[i] / cap.fps)
                voice=list(narration.place(clips,starts))
                words=[]
                if _planned and any(line.words for line in _planned.values()):
                    from .word_timing import timeline as word_track, captions as highlight_words
                    words=word_track(_planned,timing)
                if word_captions:
                    keysound.mux(target,cap,keyboard,voice,level,word_track=highlight_words(words))
                else:
                    keysound.mux(target,cap,keyboard,voice,level)
                stats=dict(pacing=pacing,scene_timing=timing,narration=speech,positions=cap.positions,draft=draft,workers=workers,encoder=cap.args[1],**vars(cap.layout),caption_fonts=fonts,caption_style=cap.caption_style,caption_design=cap.caption_design,scenes=len(edits),**cap.caption_effects,badge_color=cap.badge_color,caption_text_transparency=cap.caption_text_transparency,caption_transparency=cap.caption_transparency,caption_align=cap.caption_align,cache_hits=cap.hits,transition_cache_hits=getattr(cap,'switch_hits',0),switches=cap.switches,frames=tick+cap.title_frames()+sum(cap.switches.values()),fps=fps,seconds=round(monotonic()-start,3))
                if "teaching" in info:
                    if __package__:
                        from .teaching import Teaching
                    else:
                        from teaching import Teaching
                    stats["teaching"]=Teaching(**info["teaching"])._review(
                        edits,timing,cap.captions,info.get("teaching_evidence",{}))
                if words:
                    stats['words']=words
                if output_fps and output_fps!=fps:
                    stats.update(frames=round(stats['frames']*output_fps/fps),fps=output_fps)
                if subtitles:
                    stats['subtitles']=lesson.write_tracks(target,subtitles,edits,timing)
                cap.voice_ends={i:offset+pcm.stat().st_size/(2*narration.RATE)
                                for i,(offset,pcm) in clips.items()}
                cap.live_extensions={i:r['extended_s'] for i,r in enumerate(timing,1) if r['pause_mode']=='live'}
                stats['live_extensions_s']=cap.live_extensions
                stats['render_seconds']=round(monotonic()-pass_start,3)
                stats['encoded_scenes']=len(edits)-cap.hits
                review_start=monotonic()
                if qa:
                    if __package__:
                        from .review import inspect
                    else:
                        from review import inspect
                    cap.output_fps=output_fps
                    cap.check_secrets=qa=="privacy"
                    stats['qa_flags']=inspect(cap,target)
                    stats['qa_seconds']=round(monotonic()-review_start,3)
                stats['seconds']=round(monotonic()-start,3)
                if __package__:
                    from .sources import save_sources
                else:
                    from sources import save_sources
                stats['sourced_scenes']=save_sources(target,edits)
                target.with_suffix('.export.json').write_text(json.dumps(stats,indent=2))
                if cap.captions and _review is not None:
                    # Keep the caption text out of the persisted export log.
                    _review["review_captions"] = {i: e["caption"] for i, e in enumerate(edits, 1)
                                                if e.get("caption")}
                return stats
            finally:
                cap.close()
                cap.abort()

        base_plan=plan
        if not auto_correct:
            return render_pass(target,edits,tmp,clips,camera)

        def render_candidate(path,rows):
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                return render_pass(path,rows,work,clips.copy(),camera)

        return repair.optimize(target,edits,plan['captions'],render_candidate,
                               max_retries,repair_pace,start)


def main(argv=None):
    p=argparse.ArgumentParser(prog="showflow export", description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('target',type=Path)
    p.add_argument('--auto-correct',action='store_true')
    p.add_argument('--max-retries',type=int,choices=range(4),default=2)
    p.add_argument('--persistent-voice-cache',action='store_const',dest='speech_options',const={'persistent':True})
    p.add_argument('--draft',action='store_true',help='Render directly to 720p 30fps for review')
    p.add_argument('--workers',choices=(1,2,'auto'),type=lambda v: v if v=='auto' else int(v),default=1)
    if __package__:
        from .mission import modes, dock_styles
    else:
        from mission import modes, dock_styles
    p.add_argument('--app-transition',choices=modes)
    p.add_argument('--dock-style',choices=dock_styles)
    p.add_argument('--timeline',type=Path)
    p.add_argument('--narration',dest='voice_script',type=Path,help='Scene-to-voice JSON file')
    p.add_argument('--kokoro-voice',help='Stock English voice for text narration (default af_heart)')
    p.add_argument('--tts',choices=narration.PROVIDERS,help='Text narration provider (default kokoro)')
    p.add_argument('--voice',help='Kokoro name or hosted provider voice ID')
    p.add_argument('--tts-model',help='Optional hosted speech model ID')
    p.add_argument('--voice-model',type=Path,help='Local Piper ONNX model for text entries')
    p.add_argument('--voice-rate',type=float,default=1,help='Synthesized speech rate (0.5 to 2)')
    p.add_argument('--voice-volume',type=float,default=1,help='Speech volume from 0 to 1')
    keysound.flag(p)
    polish.flags(p)
    add_caption_flags(p)
    p.add_argument('--subtitles',nargs='+',choices=('srt','vtt'),default=())
    p.add_argument('--sync',choices=('scene','action','settled','auto'),default='scene')
    p.add_argument('--breathing-room',type=float,default=.28)
    add_layout_flags(p)
    p.add_argument('--captions',action=argparse.BooleanOptionalAction,default=None)
    p.add_argument('--frame',action=argparse.BooleanOptionalAction,default=True)
    p.add_argument('--camera',type=lambda v: v if v=='smart' else float(v))
    p.add_argument('--cursor',choices=['mac','ubuntu','none'])
    p.add_argument('--pacing',choices=narration.PACING,default='original')
    p.add_argument('--resolution',choices=['source','1080p','720p','vertical'],default='source')
    p.add_argument('--encoder',default='auto')
    p.add_argument('--profile',choices=['fast','balanced','quality'],default='balanced')
    p.add_argument('--preflight',action='store_true',help='Check script and estimate hosted usage without rendering')
    print(json.dumps(export(**vars(p.parse_args(argv)))))


if __name__ == '__main__':
    main()
