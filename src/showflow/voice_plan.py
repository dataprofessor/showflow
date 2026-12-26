"""Prepare narration before interacting. Audio lives only on the Recorder."""
from array import array
from dataclasses import dataclass, replace
from pathlib import Path
import re
import tempfile
import wave

from .keysound import RATE
from .privacy import scrub


@dataclass(frozen=True)
class Line:
    samples: bytes
    cue: float | None
    words: tuple = ()
    lead: int = 0
    cut: int = 0
    offset: float | None = None

    @property
    def duration(self):
        return len(self.samples)/(2*RATE)


def segment(voice, text):
    with tempfile.TemporaryDirectory() as tmp:
        path = replace(voice, volume=1).preview(text, Path(tmp)/'line.wav')
        with wave.open(str(path)) as wav:
            data = array('h', wav.readframes(wav.getnframes()))
    # Remove padding at the splice while retaining quiet initial consonants.
    first = next((i for i,v in enumerate(data) if abs(v)>100), None)
    if first is None:
        raise ValueError('Speech synthesis produced silence')
    last = next(i for i in reversed(range(len(data))) if abs(data[i])>100)
    return data[max(0, first-RATE//100):last+RATE//50].tobytes()


def prepare(voice, text, target=None, cue=None, *, word_timing=False):
    if not isinstance(text,str) or not text.strip() or scrub(text)!=text:
        raise ValueError('Use plain narration without credentials')
    word = cue or target
    hit = re.search(r'(?<!\w)'+re.escape(word)+r'(?!\w)',text,re.I) if word else None
    if cue is not None and (not cue or not hit):
        raise ValueError('The spoken cue must occur in the narration')
    if word_timing:
        from .word_timing import synthesize
        return Line(*synthesize(voice,text,hit))
    if not hit:
        return Line(segment(voice,text),None)
    # Measure actual PCM, including the pause between utterances. No word-rate estimate.
    prefix = text[:hit.start()].strip()
    before = b''
    if prefix and any(c.isalnum() for c in prefix):
        before = segment(voice,prefix) + bytes(2*(RATE//16))
    return Line(before+segment(voice,text[hit.start():]),len(before)/(2*RATE))


def materialize(lines, edits, folder, stats):
    clips = {}
    for i,edit in enumerate(edits,1):
        if edit.get("reuse"):
            continue
        n=edit["scene"]
        line=lines.get(n)
        if line and line.offset is not None:
            if ((line.cut and (i==len(edits) or edits[i]["scene"]!=n+1 or edits[i].get("reuse")))
                    or (line.offset==0 and (i==1 or edits[i-2]["scene"]!=n-1 or edits[i-2].get("reuse")))):
                raise ValueError("Keep linked spoken selections together and in order")
    for i,edit in enumerate(edits,1):
        line = lines.get(edit.get('voice_id',edit['scene']))
        if line is None:
            continue
        pcm = Path(folder)/f'planned-{i}.pcm'
        pcm.write_bytes(line.samples)
        clips[i] = (.18 if line.offset is None else line.offset,pcm)
        if line.offset is not None:
            if edit.get('speed',1)!=1:
                raise ValueError('Re-plan linked selections after changing speed')
            edit.update(lead_frames=line.lead,cut_frames=line.cut, sync='scene')
            edit['geometry']=dict(edit['geometry'],selection_at=line.offset+line.cue)
        if line.cue is not None:
            edit['cue_s'] = line.cue
    stats.update(planned=True,lines=len(clips),reused=len(clips))
    return clips


def sequence(line, cues, events, fps):
    """Partition one utterance at video frame boundaries without repeating samples."""
    if len(events)!=len(cues) or len(cues)<2:
        raise ValueError("Provide two or more spoken and visible cues")
    words=iter(line.words)
    times=[]
    for cue in cues:
        match=next((w for w in words if w['text'].strip(".,?!:;").casefold()==cue.casefold()),None)
        if not match:
            raise ValueError("Spoken cues must be individual words in reading order")
        times.append(match["start"])
    lead=max(0,round((.18+times[0]-events[0])*fps))
    start=events[0]+lead/fps-times[0]
    cuts=[0]+[round((start+t-e)*fps) for t,e in zip(times[1:],events[1:])]
    samples=[0]+[round((cut/fps-start)*RATE) for cut in cuts[1:]]+[len(line.samples)//2]
    parts=[]
    for i,(a,b) in enumerate(zip(samples,samples[1:])):
        cut=cuts[i+1]-cuts[i] if i+1<len(cuts) else 0
        pad=0 if i else lead
        if a>=b or (i+1<len(cuts) and cut<pad+(events[i]+.08)*fps):
            raise ValueError("Space spoken cues farther apart to finish each selection")
        group=tuple(dict(w,start=w["start"]-a/RATE,end=w["end"]-a/RATE)
                    for w in line.words if a<=round(w["start"]*RATE)<b)
        parts.append(Line(line.samples[a*2:b*2],times[i]-a/RATE,group,pad,cut,0 if i else start))
    return parts
