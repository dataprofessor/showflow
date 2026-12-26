"""Deterministic gesture geometry and video-clock scrolling."""
if __package__:
    from . import keysound
else:
    import keysound
import math
import random


def settings(plan, step, index):
    options = {**plan.get("motion", {}), **step.get("motion", {})}
    profile=step.get('humanization',plan.get('humanization','natural'))
    defaults={
        'natural':{},
        'precise':dict(curve=0,overshoot=0,vary_clicks=False,approach=0,hesitation=.12),
        'instructor':dict(approach=.28,overshoot=0,scroll_speed=.85),
        'energetic':dict(approach=.32,hesitation=.11,scroll_speed=1.2),
    }
    if profile not in defaults:
        raise ValueError('Unknown humanization profile')
    rng = random.Random(f"{options.get('seed', 17)}:{index}")
    if profile=='instructor':
        defaults[profile]['hesitation']=rng.uniform(.28,.43)
    options={**defaults[profile],**options}
    return dict(profile=profile,curve=rng.choice([-1,1])*options.get("curve", rng.uniform(.028,.061)),
                overshoot=options.get("overshoot", rng.uniform(1,4) if index%3==2 else 0),
                offset=(rng.uniform(-.12,.12),rng.uniform(-.1,.1))
                if options.get("vary_clicks", True) else (0,0),
                hesitation=options.get("hesitation",rng.uniform(.16,.30)),
                hide=options.get("hide_typing",True),
                park=options.get("park","auto"),
                approach=options.get('approach',rng.uniform(.12,.34)),
                press_ms=rng.randint(62,105),
                scroll_speed=options.get("scroll_speed",1))


def aim(target, offset=(0,0), position=None):
    # Playwright dispatch positions are relative to the padding box.
    return target.evaluate("""(el,[offset,position]) => {
        const b=el.getBoundingClientRect(), k=el.currentCSSZoom||1;
        const w=b.width-2*(el.clientLeft||0),h=b.height-2*(el.clientTop||0);
        const dx=b.left+(el.clientLeft||0),dy=b.top+(el.clientTop||0);
        const x=position ? w*position[0] : w/2+Math.max(-16*k,Math.min(16*k,w*offset[0]));
        const y=position ? h*position[1] : h/2+Math.max(-7*k,Math.min(7*k,h*offset[1]));
        // Monaco rows fill the editor. Aim at the glyphs rather than empty space.
        if (!position && el.matches('.monaco-editor .view-line')) {
            const range=document.createRange();
            range.selectNodeContents(el);
            const r=range.getBoundingClientRect();
            const px=r.left+r.width*.62, py=r.top+r.height/2;
            if(r.width && el.contains(document.elementFromPoint(px,py)))
                return [px,py,{x:(px-dx)/k,y:(py-dy)/k}];
        }
        if (!position && !el.contains(document.elementFromPoint(dx+x,dy+y)))
            return [b.left+b.width/2,b.top+b.height/2,null];
        return [dx+x,dy+y,{x,y}];
    }""",[offset,position])


def progress(t, style):
    if style=='smooth':
        return t*t*(3-2*t)
    if style=='wheel':
        tick=min(5,int(6*t))
        return (tick+progress(min(1, (6*t-tick)*1.55),'smooth'))/6
    if style!='trackpad':
        raise ValueError('Unknown scroll style')
    return 1-(1-t)**4*(1+4*t)


def cadence(text,speed,seed):
    # Correlated bursts within words, short breaks at token boundaries.
    rng=random.Random(seed)
    rhythm=1.
    for i,ch in enumerate(text):
        rhythm=.65*rhythm+.35*rng.uniform(.65,1.35)
        delay=12/speed*rhythm*rng.uniform(.81,1.17)
        if ch.isspace():
            delay*=rng.uniform(1.55,2.05)
        elif ch in ',.;:!?':
            delay*=1.38
        elif ch in '/\\' and i and i+1<len(text):
            delay*=1.22
        elif ch in '=([{' and i:
            delay*=1.32
        elif i and text[i-1]==ch:
            delay*=.78
        yield delay


def type_text(target, step, speed, index, on_key=None):
    from time import monotonic
    if not 1 <= speed <= 400:
        raise ValueError('typing_speed must be 1 to 400 words per minute')
    target.focus()
    for ch,interval in zip(step['value'],cadence(step['value'],speed,index)):
        delay=step.get('delay_ms',1000*interval)
        start = monotonic()
        target.press_sequentially(ch,delay=0)
        if on_key:
            on_key(keysound.family(ch), delay / 1000)
        remaining = delay - 1000 * (monotonic() - start)
        if remaining > 0 and not (step.get('capture_speed')=='fast' and on_key):
            target.page.wait_for_timeout(remaining)


# The first scrollable ancestor owns a nested scroll. Keep its motion in
# local CSS pixels, even with page zoom enabled.
PANEL = """el => {
    for(let p=el.parentElement;p && p!==document.scrollingElement;p=p.parentElement){
        if(/auto|scroll/.test(getComputedStyle(p).overflowY) && p.scrollHeight>p.clientHeight+1)
            return p;
    }
    return null;
}"""


def scroll(page, target, cap, speed, anchor, style='trackpad', delta=None):
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError('scroll_speed must be positive')
    start,end,factor,maximum = target.evaluate("""el => {
        const panel=("""+PANEL+""")(el);
        const node=panel||document.scrollingElement;
        const k=panel ? panel.currentCSSZoom||1 : 1;
        const top=panel ? panel.getBoundingClientRect().top : 0;
        const dest=node.scrollTop+(el.getBoundingClientRect().top-top)/k-node.clientHeight*.26;
        return [node.scrollTop,Math.max(0,Math.min(node.scrollHeight-node.clientHeight,dest)),k,node.scrollHeight-node.clientHeight];
    }""")
    if delta is not None:
        end=min(maximum,max(0,start+delta/factor))
    distance=abs(end-start)*factor*getattr(page,'_density',1)/cap.scale
    if distance < 1:
        if delta:
            raise ValueError("Scroll limit reached. The requested panel cannot move further")
        return 0
    duration=min(2.7,.38+distance*.00043)/speed
    count=max(2, round(duration*cap.fps))
    owner = target.evaluate_handle("el => (" + PANEL + ")(el) || document.scrollingElement")
    try:
        return _move_panel(target, owner, cap, start, end, count, style, anchor)
    finally:
        owner.dispose()


def _move_panel(target, owner, cap, start, end, count, style, anchor):
    previous_y = None
    for i in range(1,count+1):
        t=i/count
        # Quick acceleration followed by a long, gentle deceleration.
        u=progress(t,style)
        y = target.evaluate("""(el,[owner,y]) => {
            const node=("""+PANEL+""")(el)||document.scrollingElement;
            if (node !== owner) throw Error('Scroll panel changed during motion');
            node.scrollTo({top:y,behavior:'instant'});
            window.__tourCursor.paint();
            return node.scrollTop;
        }""",[owner,start+(end-start)*u])
        if y != previous_y or not hasattr(cap,'snapshot'):
            image = anchor()
        previous_y = y
        cap.hold(image,1/cap.fps)
    actual = owner.evaluate("node => node.scrollTop")
    if abs(actual - end) > 1 or (actual - start) * (end - start) <= 0:
        raise ValueError("The intended panel did not reach the requested scroll position")
    return count


def parking_point(page, target, mode):
    if not mode:
        return None
    return target.evaluate("""(el,mode) => {
        const {x,y,hidden}=window.__tourCursor, r=el.getBoundingClientRect();
        if(hidden || document.querySelector('[role=tooltip]:not([hidden]):not([aria-hidden=true]),[aria-expanded=true]:focus,[role=menu]:focus-within')) return null;
        if(el.matches('input,textarea,select,[contenteditable=true],[aria-haspopup],[aria-expanded=true]')) return null;
        if(el.matches('.monaco-editor .view-line')) {
            const text=document.createRange();
            text.selectNodeContents(el);
            const glyphs=text.getBoundingClientRect();
            const dest=glyphs.right+Math.max(18,glyphs.height);
            if(dest<r.right && el.contains(document.elementFromPoint(dest,y)) && x<glyphs.right)
                return [dest,y];
            return null;
        }
        const k=innerWidth/1920, p=32*k;
        if(mode==='auto' && (x<r.left-p || x>r.right+p || y<r.top-p || y>r.bottom+p))
            return null;
        const candidates=[];
        for(const a of [r.left-p,r.right+p,p,innerWidth-p])
          for(const b of [y,innerHeight*.43,innerHeight*.73,r.bottom+p,r.top-p]){
            if(a<p || b<p || a>innerWidth-p || b>innerHeight-p) continue;
            if(a>r.left-p/2 && a<r.right+p/2 && b>r.top-p/2 && b<r.bottom+p/2)continue;
            const node=document.elementFromPoint(a,b);
            if(!node || node.closest('a,button,pre,code,input,img,video,textarea,[role=button],[contenteditable]')) continue;
            if(!['auto','default'].includes(getComputedStyle(node).cursor))continue;
            const range=document.caretRangeFromPoint(a,b);
            if(range?.startContainer.nodeType===3){
              range.selectNodeContents(range.startContainer);
              if([...range.getClientRects()].some(q=>a>=q.left-p/2&&a<=q.right+p/2&&b>=q.top-p/2&&b<=q.bottom+p/2))continue;
            }
            const dist=Math.hypot(x-a,y-b);
            if(mode==='auto' && dist>innerWidth*.24) continue;
            // Do not pass through another control and open its hover state.
            let clear=true;
            for(let i=1;i<8;i++){
              const mid=document.elementFromPoint(x+(a-x)*i/8,y+(b-y)*i/8);
              if(mid && !el.contains(mid) && mid.closest('a,button,input,[role=button],[aria-haspopup]'))clear=false;
            }
            if(clear)candidates.push([a,b,dist]);
          }
        return candidates.sort((a,b)=>a[2]-b[2])[0]?.slice(0,2)||null;
    }""",mode)


def scroll_entry(target):
    """Find a visible point in the target's column that receives page scrolling."""
    return target.evaluate("""el => {
        const {x,y,hidden} = window.__tourCursor;
        const scroller=("""+PANEL+""")(el);
        if(scroller){
            const r=scroller.getBoundingClientRect();
            const hit=(x,y)=>{const n=document.elementFromPoint(x,y);
                return n && (n===scroller || ("""+PANEL+""")(n)===scroller)};
            if(!hidden && hit(x,y))return null;
            for(const v of [.45,.65,.25,.8,.15])
              for(const u of [.65,.35,.85,.15]){
                const a=r.left+u*r.width,b=r.top+v*r.height;
                if(hit(a,b))return [a,b];
              }
            throw Error('Scroll panel is offscreen. Scroll its parent into view first.');
        }
        const pane = el.closest('article,main,[role=main]');
        let area = pane || el;
        // A target card can be below the fold. Walk up to its visible column.
        while (area.parentElement && area !== document.body) {
            const b = area.getBoundingClientRect();
            if (b.width >= innerWidth*.25 && b.top < innerHeight*.6 &&
                b.bottom > innerHeight*.4) break;
            area = area.parentElement;
        }
        const box = area.getBoundingClientRect();
        const left=Math.max(0,box.left), right=Math.min(innerWidth,box.right);
        const top=Math.max(0,box.top), bottom=Math.min(innerHeight,box.bottom);
        function hit(a,b) {
            const node=document.elementFromPoint(a,b);
            if (!node || !area.contains(node) ||
                node.closest('aside,nav,header,footer,[role=navigation],[role=complementary],iframe')) return null;
            for(let n=node;n && n!==document.body;n=n.parentElement){
                const css=getComputedStyle(n);
                if (['sticky','fixed'].includes(css.position) ||
                    (/(auto|scroll)/.test(css.overflowY) && n.scrollHeight>n.clientHeight+1)) return null;
            }
            return node;
        }
        if (!hidden && hit(x,y)) return null;
        let fallback=null;
        for(const v of [.48,.41,.55,.62,.35,.72,.28,.8]){
            for(const u of [.46,.36,.56,.25,.65,.15,.77,.88,.08]){
                const a=Math.round(left+u*(right-left)), b=Math.round(top+v*(bottom-top));
                const node=hit(a,b);
                if (!node) continue;
                fallback ??= [a,b];
                if (node.closest('button,a,pre,code,textarea,input,img,video,[role=button]')) continue;
                const range=document.caretRangeFromPoint(a,b);
                if(range?.startContainer.nodeType===3){
                    range.selectNodeContents(range.startContainer);
                    if([...range.getClientRects()].some(r=>a>=r.left-16 && a<=r.right+16 &&
                        b>=r.top-16 && b<=r.bottom+16)) continue;
                }
                return [a,b];
            }
        }
        if(!fallback) throw Error('No visible page scroll surface for target');
        return fallback;
    }""")
