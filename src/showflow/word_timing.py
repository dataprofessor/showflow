"""Word boundaries from the verified Kokoro model's own duration head."""
from functools import lru_cache
from pathlib import Path
import re
import tempfile

from . import stock_voice
from .keysound import RATE


@lru_cache(maxsize=1)
def engine():
    try:
        import onnx
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise RuntimeError("Install showflow[words] and run showflow download") from exc
    # Only the bundled v1.0 graph has this particular internal tensor layout.
    if not all(stock_voice.valid(stock_voice.HOME/name,digest)
               for name,digest in stock_voice.FILES.items()):
        raise ValueError('Missing or damaged Kokoro files. Run showflow download')
    model, voices = (stock_voice.HOME/name for name in stock_voice.FILES)
    graph = onnx.load(model)
    graph.graph.node.append(onnx.helper.make_node(
        'Identity', ['/encoder/Cast_output_0'], ['duration']))
    graph.graph.output.append(onnx.helper.make_tensor_value_info(
        'duration', onnx.TensorProto.INT64, [1, None]))
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'timed.onnx'
        onnx.save(graph, path)
        return Kokoro(str(path), str(voices))


def synthesize(voice, text, hit):
    import numpy as np
    model=engine()
    lang='en-gb' if voice.voice.startswith('b') else 'en-us'
    tokens=list(re.finditer(r'\S+',text))
    groups=model.tokenizer.phonemize(text,lang=lang).split()
    # eSpeak sometimes joins adjacent words. Retain explicit phonetic boundaries
    # in that case, still generating the whole sentence in one model call.
    if len(groups)!=len(tokens) or voice.pronunciation:
        groups=[]
        for token in tokens:
            word=token.group()
            if voice.pronunciation:
                pattern='|'.join(re.escape(k) for k in sorted(voice.pronunciation,key=len,reverse=True))
                word=re.sub(r'(?<!\w)(?:'+pattern+r')(?!\w)',lambda m:voice.pronunciation[m.group()],word)
            groups.append(model.tokenizer.phonemize(word,lang=lang).strip())
    groups=[model.tokenizer.known(group) for group in groups]
    phonemes=' '.join(groups)
    if not all(groups) or len(phonemes)>500:
        raise ValueError('Use shorter narration with punctuation attached to spoken words')
    audio, rate, spans=model.create_timed(phonemes,voice=voice.voice,speed=voice.speed,
                                          lang=lang,is_phonemes=True)
    if rate!=RATE or ''.join(t.phoneme for t in spans)!=phonemes:
        raise ValueError('Cannot align these words reliably. Try a shorter sentence.')
    words=[]
    cursor=0
    cue=None
    for token,group in zip(tokens,groups,strict=True):
        first=spans[cursor].start
        last=spans[cursor+len(group)-1].end
        if last<=first or (words and first<words[-1]['end']):
            raise ValueError('Invalid word boundaries from Kokoro')
        words.append(dict(text=token.group(),start=first,end=last))
        if hit and token.start()<=hit.start()<token.end():
            cue=first
        cursor+=len(group)+1
    peak=float(np.max(np.abs(audio)))
    if not peak:
        raise ValueError('Speech synthesis produced silence')
    pcm=(audio*(.9*32767/peak)).astype('<i2').tobytes()
    return pcm,cue,tuple(words)


def timeline(lines, timing):
    words=[]
    for row in timing:
        line=lines.get(row.get('voice_id',row['scene']))
        if line is None or row['voice_start_s'] is None:
            continue
        base=row['start']+row['voice_start_s']
        for word in line.words:
            words.append(dict(scene=row['scene'],text=word['text'],
                              start=base+word['start'],end=base+word['end']))
    return words


def captions(words):
    """Group short phrases, keeping the current word in a fixed position."""
    def stamp(seconds):
        minutes, cs=divmod(round(seconds*100),6000)
        return f'{minutes//60}:{minutes%60:02}:{cs//100:02}.{cs%100:02}'

    lines=['''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Words,DejaVu Sans,52,&H00FFFFFF,&H00FFFFFF,&H00181410,&H261C1511,-1,0,0,0,100,100,0,0,4,0,14,2,56,56,64,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text''']
    groups=[]
    for word in words:
        if (not groups or groups[-1][-1]['scene']!=word['scene']
                or groups[-1][-1]['text'].endswith(('.','?','!',',',';'))
                or sum(len(w['text'])+1 for w in groups[-1])+len(word['text'])>42):
            groups.append([])
        groups[-1].append(word)
    for group in groups:
        texts=[w['text'].translate(str.maketrans({'{':'(', '}':')',chr(92):'/'})) for w in group]
        for i,w in enumerate(group):
            parts=texts.copy()
            parts[i]=r'{\c&HFFE16B&}'+parts[i]+r'{\r}'
            end=group[i+1]['start'] if i+1<len(group) else w['end']
            lines.append(f"Dialogue: 0,{stamp(w['start'])},{stamp(end)},Words,,0,0,0,,{' '.join(parts)}")
    return '\n'.join(lines)+'\n'
