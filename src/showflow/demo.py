import argparse
if __package__:
    from .preferences import appearance_flags, project_output
else:
    from preferences import appearance_flags, project_output
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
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
    parser.add_argument('--browser-frame',choices=['chrome','safari','none'],default='chrome')
    parser.add_argument('--captions',action=argparse.BooleanOptionalAction,default=False)
    parser.add_argument("--lab" ,action="store_true")
    args = parser.parse_args(argv)
    args.output=project_output(args.output,'lab' if args.lab else 'cursor-demo')
    print(f'Writing {args.output}')
    handler = partial(SimpleHTTPRequestHandler,directory=Path(__file__).parent)
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            plan = dict(fps=args.fps,os=args.os or 'mac',theme=args.theme or 'system',zoom=args.zoom or 1,browser_frame=args.browser_frame,captions=args.captions,resolution=args.resolution,cursor_speed=args.cursor_speed, url=f'http://127.0.0.1:{server.server_port}/demo.html')
            steps = [
              dict(action='click',target='input',caption='The arrow becomes an I-beam over the search field.',hold=2.1),
              dict(action='type',target='input',value='Coast',result='Coast',caption='The insertion caret follows the text.',lead=.25,hold=1.6),
              dict(action='click',target='#coast',expect='.selected',caption='The pointing hand selects a photo.',lead=.3,hold=1.5),
              dict(action='click',target='#save',expect='#saved',caption='Click Save to add the photo to the collection.',lead=.35,hold=1.9)]
            if args.lab:
                plan['url']=plan['url'].replace('demo.html','lab.html')
                steps=json.loads(Path(__file__).with_name('lab.json').read_text())
                for step in steps:
                    step.update(lead=.25,hold=.8)
            for key in ('chrome_ui_scale','cursor_style','scroll_style','typing_speed','project','caption_text_transparency','caption_transparency','caption_blur','caption_fade','badge_color','caption_font','caption_align','browser_padding','background','caption_position'):
                if getattr(args,key) is not None:
                    plan[key]=getattr(args,key)
            run(plan,steps,args.output)
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
