"""One conservative, offline correction pass. Never replay browser events."""
if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
import argparse
import json
from pathlib import Path
import re
if __package__:
    from .pacing import PACES
else:
    from pacing import PACES


def reading_time(text,pace):
    text=plain(text)
    return (.6+len(text.split())/3.1+.24*sum(len(x.split()) for x in re.findall(r'`([^`]+)`',text)))*PACES[pace]


def issues(edits,qa,pace,captions):
    active=[e for e in edits if e.get('enabled',True)]
    if len(active)!=len(qa['scenes']):
        raise ValueError('QA does not match timeline')
    flags=set()
    for edit,row in zip(active,qa['scenes']):
        i=row['scene']
        flags.update((i,issue) for issue in row['issues'])
        text=edit.get('caption','')
        if captions and text and not edit.get('explicit_hold'):
            budget=reading_time(text,pace)
            if budget>row['end']-row['start']+.15:
                flags.add((i,'Short reading time'))
    return flags


def suggest(edits,qa,flags,pace='natural'):
    changes=[]
    active=[e for e in edits if e.get('enabled',True)]
    for e,row in zip(active,qa['scenes']):
        i=row['scene']
        fixes={}
        if (i,'Possible caption overlap with the interaction target') in flags:
            pos=row['position']
            fixes['caption_align']=pos.removeprefix('top-') if pos.startswith('top-') else 'top-'+pos.removeprefix('bottom-')
        if (i,'Possible low caption contrast') in flags:
            fixes['caption_transparency']=.12
        if (i,'Interaction target extends beyond the visible page') in flags and e.get('camera',1)!=1:
            fixes['camera']=1
        if (i,'Short reading time') in flags:
            shortfall=reading_time(e['caption'],pace)-(row['end']-row['start'])
            fixes['hold']=min(60,round(float(e.get('hold',0))+shortfall+.1,3))
        if fixes:
            e.update(fixes)
            changes.append(dict(scene=i,changes=fixes))
    return changes


def improve(movie,workers=2,pace='natural'):
    if __package__:
        from .export import export
    else:
        from export import export
    root=movie.with_suffix('.project')
    edits=json.loads((root/'timeline.json').read_text())
    captions=json.loads((root/'project.json').read_text())['captions']
    qa=json.loads(movie.with_suffix('.qa.json').read_text())
    before=issues(edits,qa,pace,captions)
    changes=suggest(edits,qa,before,pace)
    report=dict(selected=str(movie),attempted=changes,before=sorted(before),remaining=sorted(before))
    if changes:
        timeline=movie.with_suffix('.revised.timeline.json')
        timeline.write_text(json.dumps(edits,indent=2))
        candidate=movie.with_suffix('.revised.mp4')
        export(root,candidate,timeline=timeline,qa=True,workers=workers,profile='fast')
        after=issues(edits,json.loads(candidate.with_suffix('.qa.json').read_text()),pace,captions)
        report['candidate_flags']=sorted(after)
        if after<before:
            report.update(selected=str(candidate),remaining=sorted(after))
    movie.with_suffix('.corrections.json').write_text(json.dumps(report,indent=2))
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(prog="showflow repair", description=__doc__)
    parser.add_argument('movie',type=Path)
    parser.add_argument('--pace',choices=PACES,default='natural')
    print(json.dumps(improve(**vars(parser.parse_args(argv))),indent=2))


if __name__ == '__main__':
    main()
