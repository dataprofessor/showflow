"""Generate a static API index using Showflow's Python signatures."""
import ast
from pathlib import Path
root = Path(__file__).resolve().parents[1]
pages = {
    'session': {'Recorder':'Capture a browser project or drive a supported native session. Use a context manager, then export the finished recording.'},
    'api': {'Project':'Load an existing project directory and export without repeating actions.', 'export':'Render a saved project as an MP4. Narration is off by default.', 'Browser':'Choose the browser frame, platform appearance, theme and page zoom.', 'Camera':'Control framing and maximum zoom.', 'Cursor':'Choose cursor style, movement and speed.', 'Caption':'Configure caption placement and styling.', 'Audio':'Configure keyboard and click sounds.', 'Narration':'Select a local voice or hosted speech provider.'},
    'playwright_record':{'record_page':'Capture an existing synchronous Playwright page as MP4.', 'async_record_page':'Capture an existing asynchronous Playwright page as MP4.'},
    'desktop':{'record_desktop':'Capture a private X11 display to a silent MP4.'},
    'workflow':{'Agent':'Plan and record a walkthrough from an intent and trusted sources.'}
}
out=['# Python API reference','Import these names from `showflow`. This reference follows the repository checkout. See the [user guide](GUIDE.md) for examples and [installation](GETTING_STARTED.md#install-showflow) for source-only features.']
def signature(fn):
    if fn.args.args and fn.args.args[0].arg in ('self','cls'):
        fn.args.args.pop(0)
    return fn.name+'('+ast.unparse(fn.args)+')'
for mod,names in pages.items():
    tree=ast.parse((root/'src/showflow'/f'{mod}.py').read_text(encoding='utf-8'))
    for name,desc in names.items():
        node=next(n for n in tree.body if getattr(n,'name',None)==name)
        out.extend(['## '+name,desc])
        if isinstance(node,ast.ClassDef):
            methods=[f for f in node.body if isinstance(f,ast.FunctionDef)]
            init=next((f for f in methods if f.name=='__init__'),None)
            if init:
                out.append('```python\n'+signature(init).replace('__init__',name)+'\n```')
            fields=[ast.unparse(n) for n in node.body if isinstance(n,ast.AnnAssign) and not n.target.id.startswith('_')]
            if fields:out.append('### '+name+' fields\n\n```python\n'+'\n'.join(fields)+'\n```')
            for f in methods:
                if not f.name.startswith('_'):out.append('### '+name+'.'+f.name+'\n\n```python\n'+signature(f)+'\n```')
        else:out.append('```python\n'+signature(node)+'\n```')
        out.append(f'[View source](https://github.com/dataprofessor/showflow/blob/master/src/showflow/{mod}.py#L{node.lineno})')
(root/'docs/reference.md').write_text('\n\n'.join(out)+'\n',encoding='utf-8')
