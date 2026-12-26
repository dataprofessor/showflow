"""Offline US and British English narration using Kokoro ONNX."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import wave

HOME = Path(os.environ.get('RECORDER_KOKORO_DIR', Path.home()/'.recorder-kokoro'))
DEFAULT = 'af_heart'
URL = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
FILES = {
    'kokoro-v1.0.int8.onnx': '6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb',
    'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
}


def valid(path, digest):
    if not path.is_file():
        return False
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest() == digest


def download():
    HOME.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HOME) as folder:
        for name,digest in FILES.items():
            if valid(HOME/name,digest):
                continue
            temp = Path(folder)/name
            with urllib.request.urlopen(URL+name,timeout=120) as response, temp.open('wb') as out:
                shutil.copyfileobj(response,out)
            if not valid(temp,digest):
                raise ValueError(f'Checksum mismatch for {name}')
            temp.replace(HOME/name)


from functools import lru_cache

def load():
    try:
        identity=tuple((str(HOME/n),(HOME/n).stat().st_mtime_ns,(HOME/n).stat().st_size) for n in FILES)
    except FileNotFoundError:
        raise ValueError('Missing or damaged Kokoro files. Run showflow download') from None
    return _engine(identity)

@lru_cache(maxsize=1)
def _engine(identity):
    if not all(valid(HOME/name,digest) for name,digest in FILES.items()):
        raise ValueError('Missing or damaged Kokoro files. Run showflow download')
    try:
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise RuntimeError('Install kokoro-onnx==0.6.1 for stock narration') from exc
    return Kokoro(*(str(HOME/name) for name in FILES))


def voices(engine):
    return sorted(name for name in engine.get_voices() if name.startswith(('af_','am_','bf_','bm_')))


def speak(engine,text,voice,rate,path):
    if voice not in voices(engine):
        raise ValueError('Unknown English Kokoro voice. Run showflow voices')
    if not text.strip() or not .5 <= rate <= 2:
        raise ValueError('Provide text and a speed between 0.5 and 2')
    audio,sample_rate = engine.create(text,voice=voice,speed=rate,
                                      lang='en-gb' if voice.startswith('b') else 'en-us')
    if not len(audio):
        raise ValueError('Kokoro returned empty audio')
    with wave.open(str(path),'wb') as out:
        out.setparams((1,2,sample_rate,0,'NONE',''))
        out.writeframes((audio.clip(-1,1)*32767).astype('<i2').tobytes())


def render(lines,rate,tmp,voice=DEFAULT,*,persistent=False,stats=None):
    """Optional private, content-addressed cache shared across local exports."""
    engine = None
    if persistent:
        if __package__:
            from .credentials import private_dir, home, check
        else:
            from credentials import private_dir, home, check
        folder=private_dir(private_dir(home())/'speech-cache')
    for i,text in enumerate(lines):
        path = Path(tmp)/f'kokoro-{i}.wav'
        if persistent:
            identity=('kokoro-1', tuple(FILES.values()), voice, float(rate), text)
            name=hashlib.sha256(repr(identity).encode()).hexdigest()
            cached=folder/(name+'.wav')
            if cached.exists():
                check(cached)
                if stats is not None:
                    stats['disk_hits']+=1
                yield cached
                continue
        if engine is None:
            engine=load()
        speak(engine,text,voice,rate,path)
        if persistent:
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as dest:
                with path.open('rb') as src:
                    shutil.copyfileobj(src,dest)
            Path(dest.name).replace(cached)
        yield path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="showflow stock-voice", description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    commands.add_parser('download')
    commands.add_parser('list')
    preview = commands.add_parser('preview')
    preview.add_argument('voice',nargs='+')
    preview.add_argument('--rate',type=float,default=1)
    preview.add_argument('--text',default="Let's plot five days of website visits from a C S V file.")
    preview.add_argument('--out',type=Path,default=Path('voice-previews'))
    args = parser.parse_args(argv)
    if args.command=='download':
        download()
    elif args.command=='list':
        print(*voices(load()),sep='\n')
    else:
        engine = load()
        args.out.mkdir(parents=True,exist_ok=True)
        for name in args.voice:
            speak(engine,args.text,name,args.rate,args.out/(name+'.wav'))


if __name__ == '__main__':
    main()
