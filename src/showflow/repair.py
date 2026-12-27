"""Review a project and conservatively correct its export. Never replay browser events."""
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
        if ((i,'Short reading time') in flags and e.get('caption')
                and not (e.get('explicit_hold') or e.get('cut_frames') or e.get('reuse')
                         or e.get('geometry',{}).get('pause_mode')=='live')):
            shortfall=reading_time(e['caption'],pace)-(row['end']-row['start'])
            if shortfall>0:
                fixes['hold']=min(60,round(float(e.get('hold',0))+shortfall+.1,3))
        if fixes:
            e.update(fixes)
            changes.append(dict(scene=i,changes=fixes))
    return changes


def optimize(target, edits, captions, render, retries, pace, start):
    """Stage each pass privately. Promote only a strict reduction in scene issues."""
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    from time import monotonic

    attempts=[]
    with TemporaryDirectory(dir=target.parent) as tmp:
        def run(rows):
            path=Path(tmp)/str(len(attempts))/target.name
            path.parent.mkdir()
            stats=render(path,deepcopy(rows))
            qa=json.loads(path.with_suffix('.qa.json').read_text())
            flags=issues(rows,qa,pace,captions)
            attempts.append(dict(flags=sorted(flags),cache_hits=stats.get('cache_hits',0),
                                 encoded_scenes=stats.get('encoded_scenes'),
                                 render_seconds=stats.get('render_seconds'),
                                 qa_seconds=stats.get('qa_seconds')))
            return path,stats,qa,flags

        path,stats,qa,before=run(edits)
        best=before
        selected=0
        allowed=best
        for n in range(1,retries+1):
            rows=deepcopy(edits)
            changes=suggest(rows,qa,allowed,pace)
            if not changes or rows==edits:
                break
            candidate,metrics,review,after=run(rows)
            attempts[-1].update(changes=changes,accepted=after<best)
            if after<best:
                path,stats,qa,best=candidate,metrics,review,after
                edits,selected,allowed=rows,n,best
            elif len(changes)>1:
                # Discard one conflicting scene and retry the remaining independent fixes.
                bad={i for i,_ in after-best}
                skip=next((c['scene'] for c in changes if c['scene'] in bad),changes[-1]['scene'])
                allowed={(i,f) for i,f in allowed if i!=skip}
            else:
                break
        summary=dict(selected_pass=selected,retries=len(attempts)-1,
                     before=sorted(before),remaining=sorted(best))
        stats.update(corrections=summary,seconds=round(monotonic()-start,3))
        path.with_suffix('.corrections.json').write_text(json.dumps(dict(summary,passes=attempts),indent=2))
        path.with_suffix('.export.json').write_text(json.dumps(stats,indent=2))
        files=list(path.parent.iterdir())
        for file in files:
            dest=target.parent/file.name
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(dest)
        for file in files:
            if file!=path:
                file.replace(target.parent/file.name)
        path.replace(target)
        return stats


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
    parser.add_argument('-o','--output',type=Path)
    parser.add_argument('--max-retries',type=int,choices=range(4))
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--narration',action='store_true',help='Read the saved script with local Kokoro')
    args=parser.parse_args(argv)
    if args.movie.is_dir():
        from .api import Project
        output=args.output or args.movie.with_suffix('.repaired.mp4')
        stats=Project.load(args.movie).export(output,auto_correct=True,repair_pace=args.pace,
            max_retries=2 if args.max_retries is None else args.max_retries,
            draft=args.draft,narration=args.narration)
        print(json.dumps(dict(output=str(output),**stats['corrections']),indent=2))
    else:
        if args.output or args.draft or args.narration or args.max_retries is not None:
            parser.error('Use a .project directory for these options')
        print(json.dumps(improve(args.movie,pace=args.pace),indent=2))


if __name__ == '__main__':
    main()
