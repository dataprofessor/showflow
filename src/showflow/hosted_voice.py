"""Explicit hosted narration. Credentials stay out of scripts and export settings."""
import json
from pathlib import Path
import re
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

if __package__:
    from .credentials import KEYS, credential, private_dir, home
else:
    from credentials import KEYS, credential, private_dir, home
import hashlib
import tempfile

MAX_BYTES = 64 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(provider, voice, model, text, key):
    headers = {'Content-Type': 'application/json'}
    data = {'text': text}
    if provider == 'fish':
        url = 'https://api.fish.audio/v1/tts'
        headers.update(Authorization='Bearer ' + key, model=model or 's3-pro')
        data.update(reference_id=voice, format='wav')
    elif provider == 'assemblyai':
        url = 'https://tts.us.assemblyai.com/v1/speech'
        headers['Authorization'] = key
        data.update(voice_id=voice, container='wav', stream=False)
        if model:
            data['model_id'] = model
    elif provider == 'elevenlabs':
        url = f'https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=wav_24000'
        headers['xi-api-key'] = key
        data['model_id'] = model or 'eleven_multilingual_v2'
    else:
        raise ValueError('Unknown hosted TTS provider')
    return Request(url, json.dumps(data).encode(), headers)


def validate(provider, voice, model, credentials=None):
    for name, value in [('voice', voice), ('tts-model', model)]:
        if name == 'tts-model' and value is None:
            continue
        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', value):
            raise ValueError(f'{provider} requires a valid --{name} ID')
    return credential(provider, credentials)


def synthesize(text, provider, voice, model, key, persistent=False, stats=None):
    if persistent:
        folder=private_dir(private_dir(home())/'speech-cache')
        digest=hashlib.sha256(json.dumps([1,provider,voice,model,text,key]).encode()).hexdigest()
        path=folder/(digest+'.wav')
        if path.exists() and path.stat().st_size<=MAX_BYTES:
            if __package__:
                from .credentials import check
            else:
                from credentials import check
            check(path)
            if stats is not None:
                stats['disk_hits']+=1
            return path.read_bytes()
    client = build_opener(NoRedirect())
    if stats is not None:
        stats['requests']+=1
        stats['characters']+=len(text)
    req = request(provider, voice, model, text, key)
    try:
        with client.open(req, timeout=120) as response:
            audio = response.read(MAX_BYTES + 1)
    except HTTPError as error:
        error.close()
        raise RuntimeError(f'{provider} TTS returned HTTP {error.code}. Check API key, voice, model and quota.') from None
    except (HTTPException, OSError):
        raise RuntimeError(f'{provider} TTS connection failed') from None
    if len(audio) > MAX_BYTES or audio[:4] != b'RIFF' or audio[8:12] != b'WAVE':
        raise ValueError(f'{provider} returned invalid or oversized WAV audio')
    if persistent:
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(audio)
        Path(f.name).replace(path)
        size=0
        for item in sorted(folder.glob('*.wav'), key=lambda f:f.stat().st_mtime, reverse=True):
            size+=item.stat().st_size
            if size>512*1024*1024:
                item.unlink(missing_ok=True)
    return audio
