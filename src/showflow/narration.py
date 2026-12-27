"""Prepare voice clips before rendering, then place them on the final clock."""
import json
from concurrent.futures import ThreadPoolExecutor
import math
from pathlib import Path
import subprocess
import sys
import wave

if __package__:
    from .keysound import RATE
    from . import hosted_voice
    from .credentials import child_env
    from .privacy import scrub
else:
    from keysound import RATE
    import hosted_voice
    from credentials import child_env
    from privacy import scrub

PROVIDERS = ("kokoro", "piper", *hosted_voice.KEYS)


def caption_script(manifest, edits):
    """Use each scene's spoken text, requiring an authored caption for silent or WAV scenes."""
    script=json.loads(Path(manifest).read_text(encoding="utf-8")) if manifest else {}
    if not isinstance(script,dict):
        raise ValueError("Narration must map scene numbers to clips")
    for edit in edits:
        key=str(edit['scene'])
        spec={} if edit.get('reuse') else script.get(key,{})
        text=spec.get('text') if isinstance(spec,dict) else None
        if isinstance(text,str) and text.strip():
            edit['caption']=' '.join(scrub(text).split())
        elif not edit.get('caption'):
            raise ValueError(f"Scene {key} needs a caption or a narration line")


def prepare(manifest, edits, count, tmp, model=None, rate=1, *, kokoro_voice=None, tts=None, voice=None, tts_model=None, credentials=None, cache=True, persistent=False, stats=None, dry_run=False, pronunciation=None):
    if not manifest:
        return {}
    manifest = Path(manifest)
    script = json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(script,dict) or set(script)-{str(i+1) for i in range(count)}:
        raise ValueError('Narration must map existing scene numbers to clips')
    if not .5 <= rate <= 2:
        raise ValueError('Voice rate must be between 0.5 and 2')
    clips = {}
    pending = []
    for index,edit in enumerate(edits,1):
        if edit.get("reuse"):
            continue
        key = str(edit['scene'])
        if key not in script:
            continue
        spec = script[key]
        if not isinstance(spec,dict) or set(spec)-{'file','text','offset'} or ('text' in spec)==('file' in spec):
            raise ValueError(f'Scene {key} needs text or a WAV file, plus optional offset')
        delay = float(spec.get('offset',.18))
        if not 0 <= delay <= 3600:
            raise ValueError('Invalid narration offset')
        if 'text' in spec:
            if not isinstance(spec['text'],str) or not spec['text'].strip():
                raise ValueError(f'Scene {key} needs nonempty text')
            source = None
        else:
            source = (manifest.parent/spec['file']).resolve()
            if not source.is_relative_to(manifest.parent.resolve()):
                raise ValueError('Keep WAV files inside the narration folder')
            with wave.open(str(source)) as wav:
                if not wav.getnframes():
                    raise ValueError(f'Empty voice clip for scene {key}')
                wav.setpos(wav.getnframes()-1)
                if not wav.readframes(1):
                    raise ValueError(f'Truncated WAV for scene {key}')
        text=spec.get('text')
        if text and pronunciation:
            import re
            pattern='|'.join(re.escape(k) for k in sorted(pronunciation,key=len,reverse=True))
            text=re.sub(r'(?<!\w)(?:'+pattern+r')(?!\w)',lambda m:pronunciation[m.group()],text)
        if text and scrub(text) != text:
            raise ValueError(f"Remove possible credentials from narration for scene {key}")
        pending.append((index,delay,source,text))
    lines = [text for _,_,_,text in pending if text is not None]
    if tts is None:
        tts = 'piper' if model else 'kokoro'
    if tts not in PROVIDERS:
        raise ValueError('Unknown TTS provider')
    if (tts == 'piper') != bool(model) or (kokoro_voice is not None and tts != 'kokoro'):
        raise ValueError('Choose one voice backend per export. Piper requires --voice-model')
    if voice is not None and (kokoro_voice is not None or tts == 'piper'):
        raise ValueError('Choose one voice per export')
    if tts_model is not None and tts not in hosted_voice.KEYS:
        raise ValueError('--tts-model requires a hosted TTS provider')
    hosted=tts in hosted_voice.KEYS
    unique=list(dict.fromkeys(lines)) if cache else lines
    if stats is None:
        stats={}
    stats.update(provider=tts,lines=len(lines),reused=len(lines)-len(unique),disk_hits=0,
                 requests=0,characters=0,max_requests=len(unique) if hosted else 0,
                 max_characters=sum(map(len,unique)) if hosted else 0)
    if lines and hosted:
        token=hosted_voice.validate(tts,voice,tts_model,credentials)
    if dry_run:
        return stats
    if lines and tts=='kokoro':
        if __package__:
            from . import stock_voice
        else:
            import stock_voice
        generated=stock_voice.render(unique,rate,tmp,voice or kokoro_voice or stock_voice.DEFAULT,
                                     persistent=persistent and cache,stats=stats)
    def normalize(source,audio,filters,pcm,index):
        result=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','wav','-i',str(source),
                        '-af',filters,'-ac','1','-ar',str(RATE),'-f','s16le',str(pcm)],
                        input=audio,env=child_env(),stderr=subprocess.PIPE)
        if result.returncode or not pcm.stat().st_size:
            raise ValueError(f'Invalid or empty narration audio at edit {index}')

    # Keep model use and hosted requests serial. Overlap local normalization
    # with synthesis, bounding queued audio and surfacing errors promptly.
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[]
        saved={}
        for index,delay,source,text in pending:
            if cache and text in saved:
                clips[index]=(delay,saved[text])
                continue
            audio=None
            filters='loudnorm=I=-18:TP=-3:LRA=9'
            if source is None and hosted:
                audio=hosted_voice.synthesize(text,tts,voice,tts_model,token,persistent and cache,stats)
                source='pipe:0'
                if rate!=1:
                    filters=f'atempo={rate},'+filters
            elif source is None and not model:
                source=next(generated)
            elif source is None:
                source=Path(tmp)/f'speech-{index}.wav'
                subprocess.run([sys.executable,'-m','piper','-m',str(Path(model).resolve()),
                                '--length-scale',str(1/rate),'-f',str(source)],
                               input=text,text=True,check=True,env=child_env())
            pcm=Path(tmp)/f'narration-{index}.pcm'
            jobs.append(pool.submit(normalize,source,audio,filters,pcm,index))
            if len(jobs)>=2 or hosted:
                jobs.pop(0).result()
            if text and cache:
                saved[text]=pcm
            clips[index]=(delay,pcm)
        for job in jobs:
            job.result()
    return clips


PACING = ("original", "adaptive", "compact", "reading")


def trim_pause(frames, bars, edit, fps, mode, voiced):
    """Remove only static tail frames, preserving explicit edits and events."""
    silent=mode=="adaptive" and not voiced
    if mode in ("original", "reading") or (silent and edit.get('geometry',{}).get('auto_hold',0)<=6):
        return 0
    if edit.get('geometry',{}).get('pause_mode')=='live' or edit.get('explicit_hold'):
        return 0
    if edit.get("hold") or edit.get("keystrokes") or edit.get("click_sound") is not None:
        return 0
    geometry = edit.get("geometry", {})
    if "auto_hold" not in geometry and edit.get("action") not in ("show", "scroll"):
        return 0
    # Older projects have no hold metadata. Only consider their final static run.
    speed = float(edit.get("speed", 1))
    limit = round(geometry.get("auto_hold", len(frames) / fps * speed) * fps / speed)
    keep = round((6 if silent else .35 if mode == "compact" else .85) * fps)
    floor = max(0, len(frames) - limit, max((at for at, _ in bars), default=0),
                round(geometry.get("event", 0) * fps / speed))
    start = len(frames) - 1
    while start > floor and frames[start - 1] == frames[-1]:
        start -= 1
    removed = max(0, len(frames) - start - keep)
    if removed:
        del frames[-removed:]
    return removed


def extend(frames, clip, fps):
    if clip:
        offset,pcm = clip
        minimum = math.ceil((offset+pcm.stat().st_size/(2*RATE)+.28)*fps)
        if minimum > len(frames):
            frames.extend([frames[-1]]*(minimum-len(frames)))


def place(clips, starts):
    for index,(offset,pcm) in clips.items():
        yield starts[index]+offset,pcm
