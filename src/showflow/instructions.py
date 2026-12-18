"""Compile a small line-oriented instruction language without a model or browser."""
import json
import re
from pathlib import Path


def compile_plan(text):
    plan={'steps':[],'pace':'natural'}
    steps=plan['steps']
    for number,line in enumerate(text.splitlines(),1):
        line=line.strip()
        if not line or line.startswith('#'):
            continue
        def match(pattern):
            return re.fullmatch(pattern,line,re.I)
        if 'url' not in plan:
            m=match(r'Open (https?://\S+)')
            if not m:
                raise ValueError(f'Line {number}: start with Open and an HTTP(S) URL')
            plan['url']=m[1]
        elif m:=match(r'(Click|Hover over|Scroll to|Show|Expect) (?:(link|button|heading|textbox|checkbox) )?"([^"]+)"'):
            target=dict(role=m[2].lower(),name=m[3]) if m[2] else dict(text=m[3])
            verb=m[1].lower()
            if verb=='expect':
                if not steps:
                    plan['ready']=target
                else:
                    steps[-1]['expect']=target
            else:
                action={'click':'click','hover over':'hover','scroll to':'scroll','show':'show'}[verb]
                steps.append(dict(action=action,target=target,caption=line))
        elif m:=match(r'(Type|Fill) "([^"]*)" (?:in|into) "([^"]+)"'):
            steps.append(dict(action=m[1].lower(),target=dict(role='textbox',name=m[3]),
                              value=m[2],caption=f'Enter text in {m[3]}'))
        elif steps and (m:=match(r'Pause (\d+(?:\.\d+)?) seconds?')) and float(m[1])>0:
            steps[-1]['hold']=float(m[1])
        elif steps and (m:=match(r'Caption (.+)')):
            steps[-1]['caption']=m[1]
        else:
            raise ValueError(f'Line {number}: unsupported instruction')
    if not steps:
        raise ValueError('Include at least one action')
    return plan


def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(prog="showflow instructions", description=__doc__)
    p.add_argument('instructions',type=Path)
    print(json.dumps(compile_plan(p.parse_args(argv).instructions.read_text()),indent=2))


if __name__ == '__main__':
    main()
