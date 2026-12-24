"""Visible Monaco selections driven by real pointer events."""
if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
import re
from math import hypot


def requested_text(step):
    """Explicit text wins. Otherwise use an unambiguous inline reference."""
    if step.get('surface')!='editor' or step.get('action')!='hover':
        return None
    if 'highlight' in step:
        text=step['highlight']
        if text is False:
            return None
        if not isinstance(text,str) or not text.strip():
            raise ValueError('highlight requires a nonempty code fragment or false')
        return text.replace('\r\n','\n')
    refs=re.findall(r'`([^`\n]+)`',plain(step.get('caption','')))
    return refs[0] if len(refs)==1 else None


BOUNDS=r"""(el,{text,occurrence})=>{
    if(!el.matches('.view-line')) return null;
    const lines=[...el.closest('.view-lines').querySelectorAll('.view-line')]
        .sort((a,b)=>a.getBoundingClientRect().top-b.getBoundingClientRect().top);
    const start=lines.indexOf(el);
    const parts=text.split('\n');
    const rows=lines.slice(start,start+parts.length);
    const content=rows.map(row=>row.textContent.replace(/\u00a0/g,' '));
    if(rows.length!==parts.length)return null;
    const source=content.join('\n');
    const offsets=[];
    for(let i=source.indexOf(text);i>=0;i=source.indexOf(text,i+text.length))
        if(i<content[0].length)offsets.push(i);
    if(!offsets.length)return null;
    if(offsets.length>1 && !occurrence)return {ambiguous:true};
    const at=offsets[(occurrence||1)-1];
    if(at===undefined)return null;
    function cell(row,index){
        const walker=document.createTreeWalker(row,NodeFilter.SHOW_TEXT);
        while(walker.nextNode()){
            const t=walker.currentNode;
            if(index<t.length){
                const r=document.createRange();
                r.setStart(t,index);r.setEnd(t,index+1);
                return r.getBoundingClientRect();
            }
            index-=t.length;
        }
        throw Error('Cannot measure the selected code');
    }
    const end=(rows.length===1?at:0)+parts.at(-1).length;
    const a=cell(el,at),b=cell(rows.at(-1),end-1);
    const from=[a.left+a.width*.16,(a.top+a.bottom)/2];
    const to=[b.right-b.width*.16,(b.top+b.bottom)/2];
    if(!el.contains(document.elementFromPoint(...from)) ||
       !rows.at(-1).contains(document.elementFromPoint(...to)))return null;
    const rects=rows.map(row=>{
        const r=document.createRange();r.selectNodeContents(row);return r.getBoundingClientRect();
    });
    const left=Math.min(...rects.map(r=>r.left)),right=Math.max(...rects.map(r=>r.right));
    const norm=(l,r)=>[l/innerWidth,a.top/innerHeight,(r-l)/innerWidth,(b.bottom-a.top)/innerHeight];
    const box=rows.length===1?norm(a.left,b.right):norm(left,right);
    const view=el.closest('.editor-scrollable')?.getBoundingClientRect();
    const park=view && [[right+28,from[1]],[left-22,from[1]],[to[0]-30,b.bottom+15]]
        .find(([x,y])=>x>view.left+3 && x<view.right-15 && y<view.bottom-14 &&
            !document.elementFromPoint(x,y)?.closest('.view-line span'));
    return {from,to,box,context:norm(left,right),park,column:end+1,count:text.length,rows:rows.length,
            right:Math.max(...rects.map(r=>r.right)),bottom:b.bottom};
}"""


def bounds(target,step):
    text=requested_text(step)
    if not text:
        return None
    if text.endswith('\n'):
        raise ValueError('End the highlight on the last visible character')
    occurrence=step.get('occurrence')
    if occurrence is not None and (type(occurrence)!=int or occurrence<1):
        raise ValueError('occurrence is one-based')
    region=target.evaluate(BOUNDS,dict(text=text,occurrence=occurrence))
    if region and region.get('ambiguous'):
        if 'highlight' not in step:
            return None
        raise ValueError('Choose an occurrence for the repeated highlight')
    if not region and 'highlight' in step:
        raise ValueError('The highlight must begin on the target line and be fully visible')
    return region


class SelectionMiss(RuntimeError):
    pass


def drag(page,cap,region,speed,opts):
    if __package__:
        from .record import glide
    else:
        from record import glide
    x,y=region['from']
    u,v=region['to']
    frames=glide(page,x,y,speed,cap,dict(opts,overshoot=0))
    cap.hold(cap.snapshot(),opts['hesitation'])
    page.mouse.down()
    try:
        cap.hold(cap.snapshot(),.07)
        # A measured sweep across glyphs. Multi-line drags arc toward the
        # right edge of the expression before settling on its closing token.
        bow=min(125,max(0,region['right']-max(x,u))*.65) if region['rows']>1 else 0
        duration=(.24+.022*hypot(u-x+bow,v-y)**.5)*.5/speed
        count=max(5,round(duration*cap.fps))
        points=[]
        for n in range(1,count+1):
            t=n/count
            f=t*t*(3-2*t)
            points.append((x+(u-x)*f+4*bow*f*(1-f),y+(v-y)*f))
        cap.move(page,points,selecting=True)
        frames+=count
    finally:
        page.mouse.up()
    page.wait_for_timeout(140)
    status=page.locator('.part.statusbar').inner_text()
    expected=rf"Col\s+{region['column']}\s*\({region['count']} selected\)"
    if not re.search(expected,status):
        raise SelectionMiss('VS Code did not confirm the requested selection: '+status[:240])
    cap.hold(cap.snapshot(),.16)
    return frames


# Measure rendered glyphs, not the width of Monaco's virtual line container.
SIDEBAR=r"""(el,count)=>{
    if(!el.matches('.view-line')) return null;
    const side=document.querySelector('.part.sidebar');
    const viewport=el.closest('.editor-scrollable');
    if(!side || !viewport)return null;
    const pane=side.getBoundingClientRect(), view=viewport.getBoundingClientRect();
    if(!pane.width || pane.right>view.left || view.bottom<=pane.top)return null;
    const lines=[...el.closest('.view-lines').querySelectorAll('.view-line')]
        .sort((a,b)=>a.getBoundingClientRect().top-b.getBoundingClientRect().top);
    const start=lines.indexOf(el);
    const right=Math.max(...lines.slice(start,start+count).map(row=>{
        const range=document.createRange();
        range.selectNodeContents(row);
        return range.getBoundingClientRect().right;
    }));
    const bar=viewport.querySelector('.scrollbar.vertical');
    const limit=view.right-(bar?.offsetWidth||0);
    const y=Math.round(view.top+view.height*.42);
    for(const sash of document.querySelectorAll('.monaco-sash.vertical:not(.disabled)')){
        const rect=sash.getBoundingClientRect(), x=Math.round(rect.left+rect.width/2);
        if(rect.width && Math.abs(x-pane.right)<9 && rect.top<y && rect.bottom>y &&
           sash.contains(document.elementFromPoint(x,y)))
            return {x,y,width:pane.width,editor:view.width,overflow:right-limit};
    }
    return null;
}"""


def sidebar_delta(layout):
    if not layout or layout['overflow']<=0:
        return 0
    from math import ceil
    # Keep the Explorer usable and avoid crossing the collapse threshold.
    return max(0,min(int(layout['width'])-180,ceil(layout['overflow'])+12))


def fit_sidebar(page,cap,target,step,speed,opts,geometry):
    if __package__:
        from .record import glide
    else:
        from record import glide
    if step.get('auto_sidebar',True) is False:
        return 0
    rows=(requested_text(step) or '').count('\n')+1
    layout=target.evaluate(SIDEBAR,rows)
    distance=sidebar_delta(layout)
    if not distance:
        return 0
    x,y=layout['x'],layout['y']
    frames=glide(page,x,y,speed,cap,dict(opts,overshoot=0))
    cap.hold(cap.snapshot(),opts['hesitation'])
    count=max(6,round((.30+.024*distance**.5)*.5/speed*cap.fps))
    page.mouse.down()
    try:
        cap.hold(cap.snapshot(),.06)
        points=[]
        for i in range(1,count+1):
            t=i/count
            points.append((x-distance*t*t*(3-2*t),y))
        cap.move(page,points,selecting=True)
    finally:
        page.mouse.up()
    page.wait_for_timeout(180)
    after=target.evaluate(SIDEBAR,rows)
    if not after or after['editor']<=layout['editor'] or after['width']>=layout['width']:
        raise RuntimeError(f'Explorer resize failed: {layout} -> {after}')
    geometry['sidebar_resize']=dict(before=layout['width'],after=after['width'],
                                    overflow_before=layout['overflow'],overflow_after=after['overflow'])
    cap.hold(cap.snapshot(),.2)
    return frames+count
