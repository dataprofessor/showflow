"""Recorded keyboard audio with a synthesized fallback. Store only timing and sound families in the edit."""
from array import array
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
import random
import subprocess
if __package__:
    from .local_assets import asset_dir
else:
    from local_assets import asset_dir

if __package__:
    from .credentials import child_env
else:
    from credentials import child_env
import tempfile
import math
import wave

if __package__:
    from . import polish
else:
    import polish

RATE = 24000
DEFAULT = .65
PITCH = dict(letter=840, symbol=965, space=360, enter=490, modifier=625, navigation=735)


def volume(value):
    if isinstance(value, bool) or not 0 <= float(value) <= 1:
        raise ValueError('keyboard_volume must be between 0 and 1')
    return float(value)


def flag(parser):
    parser.add_argument('--keyboard-volume', type=volume, help='Keyboard level, 0 to mute, default 0.65')


def family(key):
    if key in (' ', 'Space'):
        return 'space'
    if key in ('Enter', 'Return', '\n', '\r'):
        return 'enter'
    if key in ('Control', 'Alt', 'Meta', 'Shift', 'ControlOrMeta'):
        return 'modifier'
    if len(key) > 1:
        return 'navigation'
    return 'letter' if key.isalpha() else 'symbol'


def mark(cap, key):
    # A shortcut lands as the last key goes down.
    parts = key.split('+') if len(key)>1 else [key]
    now = cap.elapsed - cap.key_start
    for i, part in enumerate(reversed(parts)):
        cap.keystrokes.append([round(max(0, now-i*.065), 5), family(part)])


def browser_events(cap, first, last, marks, max_gap):
    # Map dispatch times to the same capped clock as Capture.motion.
    frames = cap.frames[first:last+1]
    clock = [cap.elapsed-cap.key_start]
    for a,b in zip(frames, frames[1:]):
        clock.append(clock[-1]+min(max_gap,b-a))
    for stamp, group in marks:
        i = max(0, min(len(frames)-1, bisect_right(frames,stamp)-1))
        cap.keystrokes.append([round(clock[i]+min(max_gap,max(0,stamp-frames[i])),5),group])


def scene_starts(cap):
    starts = {}
    tick = polish.CARD_SECONDS*cap.fps if cap.style.get('intro') else 0
    for i, edit in cap.edits.items():
        tick += getattr(cap,'switches',{}).get(i,0)
        starts[i] = tick/cap.fps
        tick += cap.lengths[i]
    return starts


def events(cap):
    starts = scene_starts(cap)
    for i, edit in cap.edits.items():
        for seconds, group in edit.get('keystrokes', []):
            yield starts[i] + seconds/float(edit.get('speed',1)), group


@lru_cache(maxsize=64)
def sample(group, variant):
    """Synthesize a switch impact and a quieter, higher return click."""
    rng = random.Random(f'{group}-{variant}')
    pitch = PITCH[group] * rng.uniform(.93, 1.07)

    def impact(freq, gain):
        clip = array('h', [0] * round(.010 * RATE))
        for i in range(round(.075 * RATE)):
            t = i / RATE
            phase = math.tau * freq * t
            ring = math.sin(phase) + .42 * math.sin(2.31 * phase)
            noise = rng.uniform(-1, 1) * math.exp(-420 * t)
            clip.append(round(gain * (ring * math.exp(-115*t) + 1.5 * noise)))
        return clip

    return impact(pitch, 4800), impact(pitch * 1.35, 2450)


def recorded_bank():
    directory = asset_dir() / 'keys'
    bundled = Path(__file__).with_name('keyboard')
    bank = {}
    for group in PITCH:
        pattern = group + '[0-9][0-9].wav'
        bank[group] = sorted(directory.glob(pattern)) or sorted(bundled.glob(pattern))
    return bank


def recorded_sample(path):
    # The two channels hold separate press and release transients.
    with wave.open(str(path)) as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (2, 2, RATE) or not 0 < f.getnframes() <= RATE:
            raise ValueError(f'Expected a stereo 16-bit 24 kHz sample up to one second long: {path.name}')
        pcm = array('h', f.readframes(f.getnframes()))
        if len(pcm) != 2*f.getnframes():
            raise ValueError(f'Truncated keyboard sample: {path.name}')
    return pcm[::2], pcm[1::2]


def mix(track, events, level, speech=()):
    bank = recorded_bank()
    samples = {}
    rng = random.Random(5418)
    previous = {}
    for i,(t,group) in enumerate(events):
        choices = bank[group] or range(6)
        variant = rng.choice([v for v in choices if v != previous.get(group)] or choices)
        previous[group] = variant
        if bank[group]:
            if variant not in samples:
                samples[variant] = recorded_sample(variant)
            down,up = samples[variant]
        else:
            down,up = sample(group,variant)
        gap = events[i+1][0]-t if i+1<len(events) else .2
        hold = min(.155,max(.055,gap*.75))*rng.uniform(.87,1.08)
        if group=='modifier':
            hold = .18
        gain = level*rng.uniform(.78,1.0)
        if any(start-.10 <= t <= end+.08 for start,end in speech):
            gain *= .30
        for at,clip in ((t,down),(t+hold,up)):
            # Sparse PCM keeps long stretches of silence out of memory.
            start = max(0,round((at-.010)*RATE))*2
            track.seek(start)
            old = array('h',track.read(len(clip)*2).ljust(len(clip)*2,b'\0'))
            track.seek(start)
            track.write(array('h',(max(-32767,min(32767,a+round(b*gain))) for a,b in zip(old,clip))))


def mux(target, cap, level, voice=(), voice_volume=1, *, word_track=None):
    level = volume(level)
    notes = sorted(events(cap))
    starts=scene_starts(cap)
    clicks=[(starts[i]+e['click_sound']/float(e.get('speed',1)),'modifier')
            for i,e in cap.edits.items() if 'click_sound' in e]
    if not voice and not clicks and (not level or not notes):
        return
    target = Path(target).resolve()
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        pcm = Path(tmp)/'keys.pcm'
        result = Path(tmp)/'mixed.mp4'
        with pcm.open('w+b') as track:
            windows = []
            for at,path in voice:
                windows.append((at,at+path.stat().st_size/(2*RATE)))
                track.seek(round(at*RATE)*2)
                with path.open('rb') as sound:
                    while data := sound.read(65536):
                        if voice_volume != 1:
                            data = array('h',(round(x*voice_volume) for x in array('h',data)))
                        track.write(data)
            if level:
                mix(track,notes,level,windows)
            if clicks:
                mix(track,clicks,.38,windows)
        video=['-c:v','copy']
        if word_track:
            (Path(tmp)/'words.ass').write_text(word_track,encoding='utf-8')
            video=['-vf','ass=words.ass','-c:v','libx264','-preset','veryfast','-crf','16','-threads','4']
        subprocess.run(['ffmpeg','-v','error','-i',str(target),'-f','s16le','-ar',str(RATE),
                        '-ac','1','-i',str(pcm),'-map','0:v:0','-map','1:a:0',
                        *video,'-af','apad','-shortest','-c:a','aac','-ar','48000',
                        '-b:a','128k','-movflags','+faststart',str(result)],check=True,env=child_env(),cwd=tmp)
        result.replace(target)
