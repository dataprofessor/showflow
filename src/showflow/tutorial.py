"""Plan a tutorial for the agent, or capture a reviewed multi-surface plan."""
if __package__:
    from . import keysound
else:
    import keysound
import argparse
import json
from pathlib import Path
import re
if __package__:
    from .preferences import load_profile
    from .notebook_route import notebook_link
else:
    from preferences import load_profile
    from notebook_route import notebook_link

CSV=Path(__file__).parent/'examples/csv'


def plan_goal(intent,profile,*,browser_only=False):
    if not intent.strip():
        raise ValueError('Describe the intended result')
    words=set(re.findall(r'[a-z0-9]+',intent.lower()))
    chart=bool(words & {'chart','plot','visualize','graph'})
    docs=browser_only or bool(words & {'docs','documentation','tour'})
    notebook=bool(words & {'ipynb','notebook','jupyter','colab'})
    code=not docs and (notebook or bool(words & {'python','streamlit','pandas','code','csv'}))
    recipe=code and not notebook and {'csv','streamlit'}<=words and chart and not words & {'line','scatter','pie','altair','plotly','matplotlib'}
    topics=[x for x in ('pandas','streamlit','jupyter','python') if x in words]
    if 'csv' in words and code:
        topics.append('pandas.read_csv')
    if 'streamlit' in words and chart and ('bar' in words or recipe):
        topics.extend(['st.bar_chart','streamlit run'])
    stages=[('browser','Check the official guides, versions and exact API signatures off camera.')]
    if notebook and (not docs or 'ipynb' in words or notebook_link(intent)):
        topics.append('Google Colab')
        stages.append(('notebook','Open the notebook in Google Colab and inspect the relevant cells and outputs.'))
    if code and (not notebook or 'streamlit' in words):
        topics.extend(['VS Code','Bash'])
        stages.extend([('editor','Open the Python file in VS Code and explain the relevant lines.'),
                       ('terminal','Show the command and its output in the integrated Bash terminal.'),
                       ('app' if 'streamlit' in words else 'output',
                        'Check the running app in the browser against the expected result.' if 'streamlit' in words else 'Check the command output.')])
    elif not any(s=='notebook' for s,_ in stages):
        stages.extend([('browser','Find the relevant page using live labels and headings.'),
                       ('browser','Show the documented steps and confirm the visible result.')])
    tools={'notebook':'Google Colab','editor':'VS Code','terminal':'Bash','app':'Browser','browser':'Browser','output':'Bash'}
    plan=dict(intent=intent,audience=profile['audience'],tone=profile['tone'],references_needed=topics,
              outline=[dict(surface=s,tool=tools[s],objective=o) for s,o in stages],requires_execution=code,
              next_action='Review the example and verify its files' if recipe else 'Agent should inspect the official sources and choose live targets')
    if any(s=='notebook' for s,_ in stages):
        plan['notebook_url']=notebook_link(intent)
        plan['next_action']='Inspect the notebook in Colab using agent.py' if plan['notebook_url'] else 'Obtain an accessible Colab link or authorization to upload this notebook'
    if recipe:
        plan.update(example='csv',app='app.py',scenes=json.loads((CSV/'scenes.json').read_text()),
                    expected='Peak: Thursday, 242 visits. Chart rendered.')
    return plan


def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2)+'\n')


def finish(output,profile):
    if profile['auto_correct'] and profile['recording']['qa'] and output.exists():
        if __package__:
            from .repair import improve
        else:
            from repair import improve
        return improve(output,workers=profile['recording']['workers'],pace=profile['recording']['pace'])['selected']
    return str(output)


def capture(args,profile):
    if __package__:
        from .lab_session import studio,Workspace
        from .verify import require_verified
    else:
        from lab_session import studio,Workspace
        from verify import require_verified
    if __package__:
        from .sources import attach
        from .record import run
    else:
        from sources import attach
        from record import run
    plan=json.loads(args.plan.read_text())
    steps=plan.get('scenes')
    if not steps:
        raise ValueError('The agent must ground the outline in live targets before recording')
    root=args.root
    info=require_verified(root,args.verification)
    if plan['app'] not in info['files'] or not plan.get('expected') or plan['expected']!=info['expected']:
        raise ValueError('Verify the selected app and expected result')
    refs=json.loads((root/'references.json').read_text())
    for s in steps:
        if s['surface']=='terminal' and s['action']!='show' or s.get('launch') and s['surface']!='terminal':
            raise ValueError('Terminal only supports showing the verified launch')
        ids=s.pop('sources')
        attach(s,dict(sources=list(range(len(ids))),technical=True,adaptation=s.get('adaptation','')),
               dict(enumerate([refs[k] for k in ids])))
    options=dict(profile['recording'],preset='dataprofessor',project=True,timeout_ms=18000)
    for key in ('caption_theme','caption_style','caption_design'):
        if getattr(args,key,None) is not None:
            options[key]=getattr(args,key)
    if options.get('caption_theme') and not getattr(args,'preferences',None):
        options.pop('caption_font',None)
    if (options.get('caption_style')=='lower-third' or options.get('caption_theme') not in (None,'classic')) and not getattr(args,'preferences',None):
        options.pop('caption_transparency',None)
        options.pop('caption_text_transparency',None)
    if args.caption_text_transparency is not None:
        options['caption_text_transparency']=args.caption_text_transparency
    if args.keyboard_volume is not None:
        options['keyboard_volume']=args.keyboard_volume
    if args.chrome_ui_scale is not None:
        options['chrome_ui_scale']=args.chrome_ui_scale
    if args.app_zoom is not None:
        options['app_zoom']=args.app_zoom
    options['app_transition']=args.app_transition
    if args.draft:
        options.update(resolution='1080p',fps=30)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    lesson=dict(app=plan["app"],steps=steps)
    with studio(root,args.env,args.verification,options['theme'],args.editor,2 if options['resolution']=='4k' else 1,lesson) as session:
        run(options,steps,args.output,workspace=Workspace(session,plan['app'],lesson['file']))
    print('Selected',finish(args.output,profile))


def main(argv=None):
    parser=argparse.ArgumentParser(prog="showflow tutorial", description=__doc__)
    subs=parser.add_subparsers(dest='mode',required=True)
    outline=subs.add_parser('plan')
    outline.add_argument('intent')
    record=subs.add_parser('record')
    for p in (outline,record):
        p.add_argument('--preferences',type=Path)
        p.add_argument('--output',type=Path,required=True)
    for name in ('env','verification','plan','root'):
        record.add_argument('--'+name,type=Path,required=True)
    if __package__:
        from .preferences import chrome_flag
    else:
        from preferences import chrome_flag
    keysound.flag(record)
    if __package__:
        from .preferences import zoom_factor
    else:
        from preferences import zoom_factor
    record.add_argument('--app-zoom',type=zoom_factor,help='Streamlit page only (default 150%%)')
    chrome_flag(record)
    if __package__:
        from .captions import text_flag, style_flags
    else:
        from captions import text_flag, style_flags
    text_flag(record)
    style_flags(record)
    if __package__:
        from .mission import modes
    else:
        from mission import modes
    record.add_argument('--app-transition',choices=modes,default='mission-control')
    record.add_argument('--editor',choices=['desktop','web'],default='desktop')
    record.add_argument('--draft',action='store_true')
    args=parser.parse_args(argv)
    profile=load_profile(args.preferences)
    if args.mode=='plan':
        save(args.output,plan_goal(args.intent,profile))
    else:
        capture(args,profile)


if __name__=='__main__':
    main()
