"""Capture only geometry and interaction state, never field contents."""
def measure(target):
    return target.evaluate("""el=>{
        const code=el.closest('pre') || (el.matches('code') && el.parentElement);
        const input=el.matches('input,textarea,select,[contenteditable=true]');
        let node=code||el;
        if(input){
            const group=el.closest('fieldset,form,[role=group]');
            if(group && group.getBoundingClientRect().height<innerHeight*.8) node=group;
        }
        const rect=node.getBoundingClientRect(), c=window.__tourCursor;
        const norm=r=>[r.left/innerWidth,r.top/innerHeight,r.width/innerWidth,r.height/innerHeight];
        const hit=document.elementFromPoint(c.x,c.y);
        const css=hit && getComputedStyle(hit).cursor;
        const style=getComputedStyle(node);
        const clipped=(node.scrollWidth>node.clientWidth+2 && ['clip','hidden'].includes(style.overflowX))
            || (node.scrollHeight>node.clientHeight+2 && ['clip','hidden'].includes(style.overflowY));
        const group=el.closest('figure,form,fieldset,[role=group],article,main,[role=main]');
        const bounds=group?.getBoundingClientRect();
        const context=bounds && bounds.width>0 && bounds.height>0 &&
            bounds.width<innerWidth*.92 && bounds.height<innerHeight*.92 &&
            bounds.left>=0 && bounds.right<=innerWidth && bounds.top>=0 && bounds.bottom<=innerHeight
            ? {content_box:norm(bounds)} : {};
        return {...context,box:norm(rect),element:norm(el.getBoundingClientRect()),clipped,
            role:code?'code':input?'form':el.matches('a,button,[role=button]')?'control':'content',
            pointer:[c.x/innerWidth,c.y/innerHeight],shape:c.hidden?null:c.kind,
            expected:css==='pointer'?'hand':css==='text'?'text':null};
    }""")


def placement(requested,edit,shot,fps,previous='center',width=1):
    if __package__:
        from .camera import project
    else:
        from camera import project
    if requested!='auto':
        return requested
    meta=edit.get('geometry',{})
    if 'box' not in meta:
        return 'center'
    tick=round(meta['event']*fps/edit.get('speed',1))
    rects=[project(meta['box'],shot,tick)]
    if meta.get('pointer') and meta['action']!='scroll':
        u,v=meta['pointer']
        rects.append(project((u-.02,v-.03,.04,.06),shot,tick))
    if shot and not meta.get('navigation'):
        rects.append(project(meta['box'],shot,shot.delay+shot.rise))
    def cost(side):
        top=side.startswith('top')
        y=0 if top else .87
        l=(1-width)/2
        score=0
        for x,b,w,h in rects:
            if x+w>=l and x<=1-l and b+h>=y and b<=y+.13:
                score+=10+min(y+.13,b+h)-max(y,b)
        return score+(.4 if top else 0)+(.6 if previous!=side else 0)
    return min(('center','top-center'),key=cost)
