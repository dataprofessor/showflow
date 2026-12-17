"""User-owned TTS credentials. Never source a shell file or read the project directory."""
import getpass
import os
from pathlib import Path
import stat
import tempfile

KEYS = {'fish':'FISH_API_KEY','assemblyai':'ASSEMBLYAI_API_KEY','elevenlabs':'ELEVENLABS_API_KEY'}

def home():
    return Path.home()/'.recorder'

def private_dir(path):
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    check(path, directory=True)
    return path

def check(path, directory=False):
    s=path.lstat()
    if not (stat.S_ISDIR if directory else stat.S_ISREG)(s.st_mode):
        raise PermissionError(f'Expected a private {"directory" if directory else "file"} at {path}')
    if os.name=='posix' and (s.st_uid!=os.getuid() or s.st_mode & 0o077):
        raise PermissionError(f'Check ownership and use chmod {"700" if directory else "600"} on {path}')

def read_keys(path):
    check(path)
    result={}
    for n,line in enumerate(path.read_text().splitlines(),1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        name,sep,value=line.partition('=')
        if not sep or name.strip() not in KEYS.values():
            raise ValueError(f'Invalid recorder credential name on line {n}')
        result[name.strip()]=value.strip().strip('"').strip("'")
    return result

def credential(provider, path=None):
    name=KEYS[provider]
    key=os.environ.get(name,'').strip()
    if not key:
        file=Path(path).expanduser() if path else home()/'.env'
        if path or file.exists():
            if not path:
                check(home(),directory=True)
            key=read_keys(file).get(name,'')
    if not key or not key.isascii() or not key.isprintable():
        raise ValueError(f'Set {name} for {provider} narration')
    return key

def child_env():
    return {k:v for k,v in os.environ.items() if k.upper() not in KEYS.values()}

def configure():
    folder=private_dir(home())
    path=folder/'.env'
    keys=read_keys(path) if path.exists() else {}
    for name in KEYS.values():
        value=getpass.getpass(f'{name} (blank to keep): ').strip()
        if value:
            if not value.isascii() or not value.isprintable():
                raise ValueError('Invalid key')
            keys[name]=value
    if keys:
        with tempfile.NamedTemporaryFile('w',dir=folder,delete=False) as f:
            for k,v in keys.items():
                f.write(f'{k}={v}\n')
        Path(f.name).replace(path)
        print(f'Saved credentials to {path}')
