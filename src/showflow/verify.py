"""Execute explicitly selected, trusted tutorial examples in a project venv."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
if __package__:
    from .credentials import child_env
else:
    from credentials import child_env
import sys
import tempfile
import venv


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(script,env,report,expected,requirements=None,notebook=None,assets=(),timeout=90):
    script=script.resolve(strict=True)
    root=script.parent
    env=env.resolve()
    py=env/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    files=[script,*assets]
    if requirements:
        files.append(requirements)
    if notebook:
        files.append(notebook)
    if any(p.resolve().parent!=root for p in files):
        raise ValueError('Keep lesson files together in one directory')
    report.parent.mkdir(parents=True,exist_ok=True)
    result=dict(status='failed',files={p.name:digest(p) for p in files},checks=[])
    report.write_text(json.dumps(result,indent=2))
    try:
        if not env.exists():
            venv.create(env,with_pip=True)
        if not (env/'pyvenv.cfg').is_file():
            raise ValueError('Choose an isolated virtual environment')
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp)
            import shutil
            for p in files:
                shutil.copyfile(p,work/p.name)
            child=dict(PATH=str(py.parent)+os.pathsep+os.environ.get('PATH',''),
                       HOME=temp,LANG='C.UTF-8',PYTHONNOUSERSITE='1',
                       JUPYTER_PLATFORM_DIRS='1',STREAMLIT_BROWSER_GATHER_USAGE_STATS='false')
            def run(label,*args,install=False):
                proc=subprocess.run([str(py),*args],cwd=work,env=child_env() if install else child,
                        capture_output=True,text=True,timeout=timeout)
                result['checks'].append(dict(name=label,exit=proc.returncode,
                       stdout=proc.stdout[-4000:] if not install else '',stderr=proc.stderr[-2000:]))
                if proc.returncode:
                    raise RuntimeError(label+' failed: '+proc.stderr[-1000:])
                return proc.stdout
            if requirements:
                pins=[s.strip() for s in requirements.read_text().splitlines() if s.strip() and not s.startswith('#')]
                if not all(re.fullmatch(r'[a-zA-Z0-9_.-]+==[a-zA-Z0-9_.+!-]+',s) for s in pins):
                    raise ValueError('Use exact package==version pins')
                run('install','-m','pip','install','--disable-pip-version-check',*pins,install=True)
                run('dependency check','-m','pip','check')
            result['python']=run('Python version','-V').strip()
            result['packages']=run('versions','-m','pip','freeze').splitlines()
            if notebook:
                run('execute notebook','-c',"""
import sys,nbformat
from nbclient import NotebookClient
nb=nbformat.read(sys.argv[1],as_version=4)
NotebookClient(nb,timeout=45,kernel_name="python3",allow_errors=False).execute()
nbformat.write(nb,"executed.ipynb")
""",notebook.name)
                executed=report.with_suffix('.ipynb')
                shutil.copyfile(work/'executed.ipynb',executed)
                result['notebook']={'file':executed.name,'sha256':digest(executed)}
            stdout=run('example','-W','default::DeprecationWarning',script.name)
            if expected and expected not in stdout:
                raise ValueError('Missing expected output: '+expected)
            result['expected']=expected
            result['warnings']=[line for c in result['checks'] for line in c['stderr'].splitlines()
                                if 'warning' in line.lower() or 'deprecated' in line.lower()]
            result['status']='passed'
    finally:
        report.write_text(json.dumps(result,indent=2))
    return result


def require_verified(root,report):
    info=json.loads(report.read_text())
    if info['status']!='passed' or not info['files']:
        raise ValueError('Run verification successfully first')
    for name,sha in info['files'].items():
        if Path(name).name!=name or digest(root/name)!=sha:
            raise ValueError('Lesson changed. Verify again: '+name)
    if 'notebook' in info:
        nb=info['notebook']
        if Path(nb['file']).name!=nb['file'] or digest(report.parent/nb['file'])!=nb['sha256']:
            raise ValueError('Executed notebook changed')
    return info


def main(argv=None):
    p=argparse.ArgumentParser(prog="showflow verify", description=__doc__)
    p.add_argument('script',type=Path)
    p.add_argument('--env',required=True,type=Path)
    p.add_argument('--report',required=True,type=Path)
    p.add_argument('--requirements',type=Path)
    p.add_argument('--notebook',type=Path)
    p.add_argument('--asset',dest='assets',type=Path,action='append',default=[])
    p.add_argument('--expected',required=True)
    p.add_argument('--timeout',type=int,default=120)
    info=verify(**vars(p.parse_args(argv)))
    print(info['status'],info['warnings'])


if __name__ == '__main__':
    main()
