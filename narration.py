"""Prepare voice clips before rendering, then place them on the final clock."""
import json
import math
from pathlib import Path
import subprocess
import sys
import wave

if __package__:
    from .keysound import RATE
    from . import hosted_voice
    from .credentials import child_env
else:
    from keysound import RATE
    import hosted_voice
    from credentials import child_env

PROVIDERS = ("kokoro", "piper", *hosted_voice.KEYS)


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
        generated=stock_voice.render(unique,rate,tmp,voice or kokoro_voice or stock_voice.DEFAULT)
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
        result=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','wav','-i',str(source),
                        '-af',filters,'-ac','1','-ar',str(RATE),'-f','s16le',str(pcm)],
                        input=audio,env=child_env(),stderr=subprocess.PIPE)
        if result.returncode or not pcm.stat().st_size:
            raise ValueError(f'Invalid or empty narration audio at edit {index}')
        if text and cache:
            saved[text]=pcm
        clips[index]=(delay,pcm)
    return clips


def extend(frames, clip, fps):
    if clip:
        offset,pcm = clip
        minimum = math.ceil((offset+pcm.stat().st_size/(2*RATE)+.28)*fps)
        if minimum > len(frames):
            frames.extend([frames[-1]]*(minimum-len(frames)))


def place(clips, starts):
    for index,(offset,pcm) in clips.items():
        yield starts[index]+offset,pcm
