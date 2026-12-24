"""Direct the temporary VS Code workspace during a verified tutorial."""
if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
if __package__:
    from . import keysound
else:
    import keysound
import ast
import re
import time
if __package__:
    from .gestures import cadence
else:
    from gestures import cadence


def prepare_edits(path, steps):
    """Work backwards from the exact file that passed verification."""
    final=path.read_bytes()
    source=final.decode()
    edits=[]
    launched=False
    for step in steps:
        launched |= bool(step.get('launch'))
        if 'replace_with' not in step:
            continue
        old,new=step.get('highlight'),step['replace_with']
        if (launched or step.get('surface')!='editor' or step.get('action')!='hover'
            or not all(isinstance(s,str) and s.strip() and s.isprintable() for s in (old,new))
            or old==new):
            raise ValueError('Use an explicit single-line replacement before launch')
        edits.append((step,old,new))
    for step,old,new in reversed(edits):
        if source.count(new)!=1:
            raise ValueError('Replacement must uniquely identify the verified result')
        step['_saved_bytes']=source.encode()
        source=source.replace(new,old,1)
    if edits:
        path.write_bytes(source.encode())
    return path,final


def verify_saved(path,expected):
    for _ in range(40):
        if path.is_file() and path.read_bytes()==expected:
            return
        time.sleep(.05)
    raise RuntimeError('Saved source differs from the planned file. Stopping before launch.')


def infer(step,lines):
    """Resolve a caption against visible Python, leaving ambiguous cases alone."""
    if 'highlight' in step or not lines:
        return step
    caption=plain(step.get('caption',''))
    refs=re.findall(r'`([^`\n]+)`',caption)
    if not refs:
        return step
    ref=refs[0].removesuffix('()')
    if re.search(r'\b(entire|whole|full|complete)\b',caption,re.I) and ref in lines[0]:
        for n in range(1,len(lines)+1):
            fragment='\n'.join(lines[:n]).lstrip()
            try:
                tree=ast.parse(fragment)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node,ast.Call) and ast.get_source_segment(fragment,node.func)==ref:
                    return dict(step,highlight=ast.get_source_segment(fragment,node))
            break
    # Parse keyword arguments, including nested calls and strings containing commas.
    def arguments():
        line=lines[0].strip()
        for fragment in ('call('+line+')',line):
            try:
                tree=ast.parse(fragment)
            except SyntaxError:
                continue
            return [(kw.arg,ast.get_source_segment(fragment,kw),ast.get_source_segment(fragment,kw.value))
                    for kw in ast.walk(tree) if isinstance(kw,ast.keyword)]
        return []
    args=arguments()
    if len(refs)==1:
        matches=[item for item in args if item[0]==ref]
        if len(matches)==1:
            _,argument,value=matches[0]
            if re.search(r'\bvalue\b',caption,re.I) and lines[0].count(value)==1:
                return dict(step,highlight=value)
            if re.search(r'\b(argument|setting)\b',caption,re.I):
                return dict(step,highlight=argument)
    if len(refs)>1:
        parts=[next((part for name,part,_ in args if name==r),r) for r in refs]
        if all(r and lines[0].count(r)==1 for r in parts):
            left=min(lines[0].index(r) for r in parts)
            right=max(lines[0].index(r)+len(r) for r in parts)
            if right-left<=64:
                return dict(step,highlight=lines[0][left:right])
    if len(refs)==1 and ref!=refs[0] and lines[0].count(ref)==1:
        return dict(step,highlight=ref)
    return step


def type_edit(page,cap,step,path,speed):
    text=step['replace_with']
    if not isinstance(speed,(float,int)) or not 1<=speed<=400:
        raise ValueError('typing_speed must be 1 to 400 words per minute')
    if not path or '_saved_bytes' not in step:
        raise ValueError('Replacement requires a prepared disposable workspace')
    if not page.evaluate("()=>!!document.activeElement.closest('.monaco-editor')"):
        raise RuntimeError('Editor lost focus before replacement')
    if len(text)>45:
        keysound.mark(cap,'Control+v')
        page.keyboard.insert_text(text)
        cap.hold(cap.snapshot(),.45)
    else:
        for char,delay in zip(text,cadence(text,speed,29)):
            keysound.mark(cap,char)
            page.keyboard.insert_text(char)
            page.wait_for_timeout(35)
            cap.hold(cap.snapshot(),delay+(.1 if char in '=,(' else 0))
    cap.hold(cap.snapshot(),.24)
    keysound.mark(cap,'Control+s')
    page.keyboard.press('Control+s')
    verify_saved(path,step['_saved_bytes'])
    cap.hold(cap.snapshot(),.28)


PANEL="""(el,rows)=>{
    const panel=document.querySelector('.part.panel');
    const screen=document.querySelector('.xterm-screen');
    if(!panel || !screen || !screen.offsetHeight)return null;
    const p=panel.getBoundingClientRect(), r=screen.getBoundingClientRect();
    const editor=document.querySelector('.monaco-editor .editor-scrollable');
    if(!editor)return null;
    const e=editor.getBoundingClientRect();
    if(p.top<e.bottom-2)return null;
    const x=Math.round(e.left+e.width*.45);
    const cell=screen.querySelector('.xterm-helper-textarea')?.offsetHeight||18;
    const line=el.getBoundingClientRect();
    const dy=el.matches('.view-line') ?
        Math.min(r.height-cell*4,line.top+line.height*(rows+1)-e.bottom) :
        -Math.min(e.height-155,cell*rows-r.height);
    if(el.matches('.view-line')?dy<5:dy>-5)return null;
    for(const sash of document.querySelectorAll('.monaco-sash.horizontal:not(.disabled)')){
        const rect=sash.getBoundingClientRect(),y=Math.round(rect.top+rect.height/2);
        if(Math.abs(y-p.top)<9 && sash.contains(document.elementFromPoint(x,y)))
            return {x,y,dy:Math.round(dy),height:p.height};
    }
    return null;
}"""


def fit_panel(page,cap,target,step,speed,opts,geometry):
    if __package__:
        from .record import glide
    else:
        from record import glide
    if not step.get('auto_panel',True):
        return 0
    rows=step.get('terminal_rows',10) if step.get('launch') else (step.get('highlight') or '').count('\n')+1
    if type(rows) is not int or rows<1:
        raise ValueError('terminal_rows must be a positive integer')
    if not step.get('launch') and not target.evaluate("el=>el.matches('.view-line')"):
        return 0
    layout=target.evaluate(PANEL,rows)
    if not layout:
        return 0
    x,y,dy=(layout[k] for k in ('x','y','dy'))
    frames=glide(page,x,y,speed,cap,dict(opts,overshoot=0))
    cap.hold(cap.snapshot(),opts['hesitation'])
    count=max(6,round((.3+.024*abs(dy)**.5)*.5/speed*cap.fps))
    page.mouse.down()
    try:
        cap.hold(cap.snapshot(),.06)
        cap.move(page,[(x,y+dy*t*t*(3-2*t)) for t in (i/count for i in range(1,count+1))],selecting=True)
    finally:
        page.mouse.up()
    page.wait_for_timeout(170)
    height=page.locator('.part.panel').evaluate('el=>el.getBoundingClientRect().height')
    if (layout['height']-height)*dy<=0:
        raise RuntimeError('VS Code panel divider did not move as expected')
    geometry['panel_resize']=dict(before=layout['height'],after=height)
    cap.hold(cap.snapshot(),.18)
    return frames+count
