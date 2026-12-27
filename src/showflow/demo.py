"""Record the live Python documentation. Internet access required."""
import argparse
if __package__:
    from .preferences import appearance_flags, project_output
else:
    from preferences import appearance_flags, project_output
from pathlib import Path
if __package__:
    from .record import run, cursor_speed, DEFAULT_CURSOR_SPEED
else:
    from record import run, cursor_speed, DEFAULT_CURSOR_SPEED

def main(argv=None):
    parser = argparse.ArgumentParser(prog="showflow demo", description=__doc__)
    parser.add_argument('--resolution',type=str.lower,choices=['1080p','4k'],default='1080p')
    parser.add_argument('--cursor-speed', type=cursor_speed, default=DEFAULT_CURSOR_SPEED)
    appearance_flags(parser)
    parser.add_argument('--fps',type=int,choices=(30,60),default=60)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--browser-frame',choices=['chrome','safari','none'],default='none')
    parser.add_argument('--captions',action=argparse.BooleanOptionalAction,default=False)
    parser.add_argument("--lab", action="store_true", help="Also type in the Python docs search field")
    args = parser.parse_args(argv)
    args.output=project_output(args.output,'lab' if args.lab else 'cursor-demo')
    print(f'Writing {args.output}')
    plan = dict(fps=args.fps, os=args.os or "mac", theme=args.theme or "system",
                zoom=args.zoom or 1, browser_frame=args.browser_frame,
                captions=args.captions, resolution=args.resolution,
                cursor_speed=args.cursor_speed, url="https://docs.python.org/3/",
                provenance=True, pace="natural")
    steps = [
        dict(action="click", target='a[href="tutorial/index.html"]:visible >> nth=0',
             caption="Open the Python tutorial.", path="/3/tutorial/index.html",
             expect="h1:has-text('The Python Tutorial')"),
        dict(action="show", target="h1", caption="The Python Tutorial"),
    ]
    if args.lab:
        steps.append(dict(action="type", target="input[name=q]:visible >> nth=0",
                          value="pathlib", result="pathlib", caption="Type pathlib in the search field."))
    for key in ('chrome_ui_scale','cursor_style','scroll_style','typing_speed','project','caption_theme','caption_style','caption_design','caption_text_transparency','caption_transparency','caption_blur','caption_fade','badge_color','caption_font','caption_align','browser_padding','background','background_theme','caption_position'):
        if getattr(args,key) is not None:
            plan[key]=getattr(args,key)
    run(plan,steps,args.output)


if __name__ == '__main__':
    main()
