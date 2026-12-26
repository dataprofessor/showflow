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
    from .mission import window_key
    from .preferences import load_profile
    from .notebook_route import notebook_link
else:
    from mission import window_key
    from preferences import load_profile
    from notebook_route import notebook_link

if __package__:
    from .continuity import DETAILS, evaluate, outline, route
else:
    from continuity import DETAILS, evaluate, outline, route

CSV=Path(__file__).parent/'examples/csv'


def _terminal_choices(plan, words):
    intent=plan['intent']
    shell_only=bool(re.search(r'\b(?:terminal|cli)[ -]only\b|\b(?:without|no|skip) (?:the )?(?:editor|code|vs code)\b',intent,re.I))
    teach_code=not shell_only and bool(re.search(
        r'\b(?:vs\s*code|visual studio code)\b|\b(?:show|explain|edit|walk through) (?:the )?(?:source|code|app\.py)\b',intent,re.I))
    rows=plan['outline']
    if not teach_code and words & {'run','launch','start','terminal','cli'} and not words & {'build','create','write','edit'}:
        shell_only=True
    if shell_only:
        for key in ('outline','scenes'):
            if key in plan:
                plan[key][:]=[row for row in plan[key] if row['surface']!='editor']
    if teach_code and not any(r['surface']=='editor' for r in rows):
        for i,row in enumerate(rows):
            if row.get('stage') in ('launch','run'):
                rows.insert(i,dict(surface='editor',tool='VS Code',objective='Show the relevant source in desktop VS Code.'))
                break
    separate="standalone" in words or "separate terminal" in intent.lower()
    editor=False
    for row in rows:
        if row['surface']=='editor':
            editor=True
        if row['surface']=='terminal':
            integrated=editor and not separate
            row.update(terminal_mode='integrated' if integrated else 'standalone',tool='Bash' if integrated else 'Terminal')
            if not row.get('stage'):
                row['objective']='Click the integrated Bash prompt and show the command and output.' if integrated else 'Show the command and output in a standalone terminal.'
        if not plan.get("window_tour") and row["surface"]=="app" and row.get('stage') in (None,'localhost') and 'streamlit' in words:
            row['objective']='Wait for successful startup and the printed URL. '+row['objective']
    if not editor:
        plan['references_needed']=[t for t in plan['references_needed'] if t!='VS Code']
    for scene in plan.get('scenes',[]):
        if scene['surface']=='terminal':
            scene['terminal_mode']='integrated' if editor else 'standalone'
            if not editor:
                scene.update(target='Terminal',sources=[k for k in scene['sources'] if k!='term'])
    # The first outline item is off-camera research. Output stays in the current shell.
    for outline_only,sequence in ((True,rows[1:]), (False,plan.get('scenes', []))):
        previous=None
        for step in sequence:
            if step['surface']=='output':
                continue
            if step.get("surface")=="terminal" and step.get("terminal_mode")=="integrated" and step.get("window"):
                step["window"]="editor"
            current=window_key(step)
            if outline_only and current[0] in ('browser','app'):
                # Two browser tasks in a high-level outline can share a window.
                current=('browser',None)
            if previous is not None and current!=previous:
                plan['app_transition']='mission-control'
                step['transition']='mission-control'
                if 'objective' in step:
                    step['objective']+=(' For the window switch, swipe up with four fingers, '
                                        'select the destination preview in Mission Control and let it expand.')
            previous=current


def plan_goal(intent,profile,*,browser_only=False):
    if not intent.strip():
        raise ValueError('Describe the intended result')
    words=set(re.findall(r'[a-z0-9]+',intent.lower()))
    if 'jupyterlab' in words:
        words.add('jupyter')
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
    if not docs and not notebook and words & {'terminal','cli','bash'} and not words & {'code','streamlit'}:
        code=True
        topics.append('Bash')
        stages.append(('terminal','Show the command and output in a standalone terminal.'))
    elif code and (not notebook or 'streamlit' in words):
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
    detail=profile.get("instructional_detail","standard")
    if detail not in DETAILS:
        raise ValueError("Choose beginner, standard or advanced")
    workflow=route(intent)
    if recipe and 'repository' not in workflow:
        # The verified CSV recipe starts with a prepared environment.
        workflow=[]
        plan["workflow"]=[]
    plan.update(instructional_detail=detail, browser_only=browser_only)
    if workflow:
        prior=[]
        if 'clone' in workflow and re.search(r'\balready[- ]cloned\b',intent,re.I):
            prior=['repository','clone']
            plan['completed_before']=prior
        remaining=[stage for stage in workflow if stage not in prior]
        plan.update(workflow=workflow, outline=[plan['outline'][0], *outline(remaining,detail)])
        if 'repository' in workflow:
            for key in ('example','app','scenes','expected'):
                plan.pop(key,None)
            plan['next_action']='Inspect the real README, runtime, OS, files and manifest before selecting commands'
        if 'open' not in workflow:
            plan['requires_execution']=True
    if notebook and "streamlit" in words and not workflow:
        # A tour of two already running tools needs no build or terminal scenes.
        text=intent.lower()
        jupyter="jupyter" in words and "colab" not in words and "ipynb" not in words and not plan.get("notebook_url")
        destination="Jupyter" if jupyter else "Google Colab"
        if (words & {"switch","switching","compare","tour","show","running","transition"}
                and not words & {"build","create","install","launch","run","start","edit","write","clone","terminal","code"}):
            app=dict(surface="app",tool="Browser",window="app",objective="Show the running Streamlit app and verify its output.")
            book=dict(surface="notebook",tool=destination,window="jupyter" if jupyter else "colab",
                      objective=f"Show the relevant cell and output in a separate {destination} browser window.")
            pair=[app,book]
            if re.search(r"\b(?:colab|jupyter(?:lab)?|notebook|ipynb)\b",text).start()<text.index("streamlit"):
                pair.reverse()
            if re.search(r"\b(?:back|return)\b",text):
                pair.append(dict(pair[0],objective="Return to the original window and verify its preserved state."))
            plan.update(outline=[plan["outline"][0],*pair],requires_execution=False,
                        references_needed=["streamlit",destination],
                        next_action="Confirm both live URLs. Use Recorder.open with separate window names and switch_window for returns.")
            plan["window_tour"]=True
        elif (not browser_only and words & {"build","create","edit","write"}
              and words & {"docs","documentation","reference"}):
            # A request for on-screen docs alongside a build is not a docs-only tour.
            names=["docs","notebook","editor","terminal","app"]
            jobs=["Consult the official API reference on screen.",
                  f"Inspect the actual data and cell output in {destination}.",
                  "Write and save the app in a disposable VS Code workspace.",
                  "Run the app from the shared working directory.",
                  "Verify the live app against the notebook output."]
            surfaces=["browser","notebook","editor","terminal","app"]
            tools=["Browser",destination,"VS Code","Terminal","Browser"]
            steps=[dict(window=n,surface=s,tool=t,objective=o)
                   for n,s,t,o in zip(names,surfaces,tools,jobs)]
            docs, book, editor, terminal, app = steps
            docs_first = re.search(r"\b(?:docs|documentation|reference) first\b|\b(?:start|begin|open) (?:with |on )?(?:the )?(?:streamlit )?(?:docs|documentation|reference)\b", text)
            if not docs_first:
                steps = [
                    dict(book, objective=f"Introduce the problem over the visible data in {destination}."),
                    dict(editor, objective="Type imports and data loading in separate narrated steps. Finish each before explaining the next."),
                    dict(docs, objective="Show the official reference while explaining the API you are about to use."),
                    dict(editor, objective="Apply the API in the same file and verify the save."),
                    terminal, app,
                ]
            if words & {"modify","change","update","return","refine","edit"}:
                steps.extend([dict(editor,objective="Change the saved code in the original editor."),
                              dict(app,objective="Verify the update in the original browser window.")])
            plan.update(outline=[plan["outline"][0],*steps],mixed_windows=True,requires_execution=True,
                        references_needed=["streamlit",destination,"VS Code","Bash"],
                        next_action="Inspect the real files, confirm notebook access and use a supervised named-window recording.")
    _terminal_choices(plan,words)
    plan['continuity']=evaluate(plan,browser_only=browser_only)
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
    check=evaluate(plan)
    if check['missing']:
        print('Instructional continuity warning',json.dumps(check['missing']))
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
    options=dict(profile['recording'],teaching_plan=plan,preset='dataprofessor',project=True,timeout_ms=18000)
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
    options['dock_style']=getattr(args,'dock_style','modern')
    if args.draft:
        options.update(resolution='1080p',fps=30)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    lesson=dict(app=plan["app"],steps=steps,
                environment="ubuntu" if options.get("os")=="ubuntu" else "macos")
    with studio(root,args.env,args.verification,options['theme'],args.editor,2 if options['resolution']=='4k' else 1,lesson) as session:
        run(options,steps,args.output,workspace=Workspace(session,plan['app'],lesson['file']))
    print('Selected',finish(args.output,profile))


def main(argv=None):
    parser=argparse.ArgumentParser(prog="showflow tutorial", description=__doc__)
    subs=parser.add_subparsers(dest='mode',required=True)
    outline=subs.add_parser('plan')
    outline.add_argument('intent')
    outline.add_argument('--instructional-detail',choices=DETAILS)
    outline.add_argument('--browser-only',action='store_true')
    review=subs.add_parser('review',help='Compare an outline with reviewed scene evidence')
    review.add_argument('plan',type=Path)
    review.add_argument('observed',type=Path)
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
        from .mission import modes, dock_styles
    else:
        from mission import modes, dock_styles
    record.add_argument('--app-transition',choices=modes,default='mission-control')
    record.add_argument('--dock-style',choices=dock_styles,default='modern')
    record.add_argument('--editor',choices=['desktop','web'],default='desktop')
    record.add_argument('--draft',action='store_true')
    args=parser.parse_args(argv)
    if args.mode=='review':
        plan=json.loads(args.plan.read_text(encoding='utf-8'))
        observed=json.loads(args.observed.read_text(encoding='utf-8'))
        result=evaluate(plan,observed,browser_only=plan.get('browser_only',False))
        print(json.dumps(result,indent=2))
        return int(bool(result['missing'] or result['unverified'] or result['unsupported']))
    profile=load_profile(args.preferences)
    if getattr(args,'instructional_detail',None):
        profile['instructional_detail']=args.instructional_detail
    if args.mode=='plan':
        save(args.output,plan_goal(args.intent,profile,browser_only=args.browser_only))
    else:
        capture(args,profile)


if __name__=='__main__':
    main()
