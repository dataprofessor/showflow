"""Explicit opt-in TOML configuration for a recording series."""
import tomllib
from pathlib import Path

from .api import Caption, Cursor, Narration


def load(path):
    data=tomllib.loads(Path(path).read_text(encoding='utf-8'))
    if data.keys()-{'video','captions','cursor','narration'} or not all(isinstance(v,dict) for v in data.values()):
        raise ValueError("Choose video, captions, cursor and narration tables")
    options=data.get('video',{}).copy()
    if options.keys()-{'resolution','fps'}:
        raise ValueError("Only resolution and fps belong in video")
    if 'captions' in data:
        options['captions']=Caption(**data['captions'])
        options['captions'].options()
    if 'cursor' in data:
        options['cursor']=Cursor(**data['cursor'])
    voice=data.get('narration',{}).copy()
    enabled=voice.pop('enabled',False)
    if type(enabled)!=bool or voice.keys()-{'provider','voice','speed','volume'}:
        raise ValueError("Choose enabled, provider, voice, speed or volume for narration")
    if voice.get('provider','kokoro')!='kokoro':
        raise ValueError("Pass hosted narration explicitly in Python")
    return options, Narration(**voice) if enabled else False
