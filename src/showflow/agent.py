"""Start an intent-led recording session controlled by an agent over JSON lines."""
if __package__:
    from . import keysound
else:
    import keysound
import argparse
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
if __package__:
    from .director import emit
    from .preferences import project_output,load_profile
else:
    from director import emit
    from preferences import project_output,load_profile
if __package__:
    from .notebook_route import colab_url,notebook_link
    from .tutorial import plan_goal,save,finish
else:
    from notebook_route import colab_url,notebook_link
    from tutorial import plan_goal,save,finish
if __package__:
    from .pacing import PACES
    from .record import run
else:
    from pacing import PACES
    from record import run


def requests():
    for line in sys.stdin:
        try:
            yield json.loads(line)
        except ValueError:
            emit(event='retry',reason='Invalid JSON command')


def main(argv=None):
    p=argparse.ArgumentParser(prog="showflow agent", description=__doc__)
    if __package__:
        from .continuity import DETAILS
    else:
        from continuity import DETAILS
    p.add_argument('intent')
    p.add_argument('--instructional-detail',choices=DETAILS)
    p.add_argument('--url',help='Starting page if the goal has no URL')
    p.add_argument('--output',type=Path)
    p.add_argument('--hide',help='Optional CSS selector for visual distractions')
    p.add_argument('--preferences',type=Path)
    p.add_argument('--pace',choices=PACES)
    p.add_argument('--draft',action='store_true',help='Capture a 1080p 30fps proof')
    p.add_argument('--captions',action=argparse.BooleanOptionalAction,default=None)
    p.add_argument('--qa',action=argparse.BooleanOptionalAction,default=None)
    if __package__:
        from .preferences import chrome_flag
    else:
        from preferences import chrome_flag
    keysound.flag(p)
    chrome_flag(p)
    if __package__:
        from .captions import text_flag, style_flags
    else:
        from captions import text_flag, style_flags
    text_flag(p)
    style_flags(p)
    args=p.parse_args(argv)
    link=re.search(r'https?://[^\s]+',args.intent)
    url=args.url or notebook_link(args.intent) or (link.group().rstrip('.,;)') if link else '')
    if urlsplit(url).path.lower().endswith('.ipynb') or ('.ipynb' in args.intent.lower() and not url):
        try:
            url=colab_url(url)
        except ValueError as exc:
            p.error(str(exc))
    if urlsplit(url).scheme not in ('https','http') or not urlsplit(url).hostname:
        p.error('The supervising agent must choose a starting URL with --url')
    output=project_output(args.output,'Walkthrough')
    profile=load_profile(args.preferences)
    if args.instructional_detail:
        profile['instructional_detail']=args.instructional_detail
    outline=plan_goal(args.intent+' '+url if args.url else args.intent,profile,browser_only=True)
    outline['intent']=args.intent
    if urlsplit(url).hostname=='colab.research.google.com':
        outline=plan_goal(args.intent+' '+url,profile,browser_only=True)
        outline['intent']=args.intent
    save(output.with_suffix('.plan.json'),outline)
    if outline['continuity']['unsupported']:
        emit(event='continuity', unsupported=outline['continuity']['unsupported'],
             reason='Use a separate desktop capture for these steps')
    options=profile['recording']
    if args.caption_theme and not args.preferences:
        options.pop('caption_font',None)
    if (args.caption_style=='lower-third' or args.caption_theme not in (None,'classic')) and not args.preferences:
        options.pop('caption_transparency',None)
        options.pop('caption_text_transparency',None)
    options.update({k:v for k,v in vars(args).items() if k in ('keyboard_volume','pace','captions','qa','chrome_ui_scale','caption_theme','caption_style','caption_design','caption_text_transparency') and v is not None})
    plan=dict(options,teaching_plan=outline,intent=args.intent,grounded=True,url=url,project=True,preset='dataprofessor')
    if args.hide:
        plan['hide']=args.hide
    if args.draft:
        plan.update(resolution='1080p',fps=30,render_profile='fast')
    emit(event='session',plan=outline,output=str(output),tools=['docs','observe','find','read','screenshot','check','act','finish'])
    run(plan,requests(),output,interactive=True)
    if output.exists():
        emit(event="review",selected=finish(output,profile))


if __name__=='__main__':
    main()
