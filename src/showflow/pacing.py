"""Timing decisions run on the output clock, independently of browser delays."""
if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
import re

PACES={'adaptive':1.,'brisk':.78,'natural':1.,'guided':1.32}


def duration(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not .05 <= value <= 60:
        raise ValueError("Use hold='auto' or 0.05–60 seconds")
    return value


def pause_kind(page, mode):
    if mode not in ('auto','static','live'):
        raise ValueError('Choose auto, static or live pause_mode')
    if mode != 'auto':
        return mode
    dynamic = page.evaluate("""() => {
        const visible = el => {
            if (!el || !el.getBoundingClientRect) return false;
            const r = el.getBoundingClientRect();
            return r.width && r.height && r.top<innerHeight && r.bottom>0 &&
                   r.left<innerWidth && r.right>0 && getComputedStyle(el).visibility==='visible';
        };
        return document.getAnimations().some(a => a.playState==='running' && visible(a.effect?.target))
            || [...document.querySelectorAll('canvas,video,[aria-busy=true],[role=progressbar],img[src*=".gif"]')]
               .some(el=>visible(el) && (el.tagName!=='VIDEO' || !el.paused));
    }""")
    return 'live' if dynamic else 'static'


def reading_pause(page, cap, image, duration, snapshot, geometry, mode):
    """Use elapsed time between real samples. Never repeat or invent an animation."""
    from time import monotonic
    kind = geometry['pause_mode'] = pause_kind(page,mode)
    if kind == 'static':
        cap.hold(image,duration)
        return
    start = monotonic()
    elapsed = 0.
    samples = 1
    while elapsed < duration:
        # Bound capture rate by both the presentation clock and screenshot cost.
        due = min(duration, elapsed + 1/cap.fps)
        delay = due - (monotonic()-start)
        if delay>0:
            page.wait_for_timeout(delay*1000)
        if monotonic()-start >= duration:
            cap.hold(image,duration-elapsed)
            break
        next_image = snapshot()
        now = min(duration,monotonic()-start)
        cap.hold(image,now-elapsed)
        elapsed,image = now,next_image
        samples += 1
    geometry['live_samples'] = samples


def timing(step,geometry,elapsed,pace):
    if pace=='fixed':
        return dict(hold=step.get('hold',1.65),reason='explicit' if 'hold' in step else 'fixed')
    rate=PACES[pace]
    caption=plain(step.get('caption',''))
    words=len(caption.split())
    code=sum(len(s.split()) for s in re.findall(r'`([^`]+)`',caption))
    # The caption is visible during the approach. New page content is not.
    remaining=(.6+words/3.1+code*.24)*rate-elapsed
    action=step['action']
    if pace=='adaptive' and geometry.get('role')=='terminal':
        reason,seconds='terminal output',min(5,2+.28*geometry.get('lines',1))
    elif pace=='adaptive' and (geometry.get('role')=='alert' or step.get('content')=='error'):
        reason,seconds='error',min(6,3+geometry.get('words',0)/8)
    elif pace=='adaptive' and action=='select':
        reason,seconds='selection',min(6,1.5+len(step.get('selected_text','').split())/3)
    elif pace=='adaptive' and geometry.get('chart_marks') and action in ('scroll','show'):
        reason='chart'
        seconds=min(7,2.1+geometry['chart_marks']**.5*.19+min(1.5,geometry.get('words',0)/45))
    elif geometry.get('role')=='code' and action in ('scroll','show'):
        reason='code'
        seconds=min(8,2.3+.4*geometry.get('lines',1)+.055*geometry.get('words',0)+.12*geometry.get('complexity',0))
    elif geometry.get('navigation'):
        reason,seconds='new page',1.65
    elif action in ('scroll','show'):
        reason='reading'
        ceiling=3 if pace=='adaptive' and step.get('overview') else 6
        seconds=min(ceiling,1.45+geometry.get('words',0)/4.5)
    elif action in ('fill','press','type'):
        reason,seconds='form result',.85
    else:
        reason,seconds='interaction',1.05
    seconds*=rate
    if remaining>seconds:
        reason,seconds='caption',remaining
    if 'hold' in step:
        reason,seconds='explicit',step['hold']
    return dict(hold=round(seconds,3),reason=reason)


def lead(step,first,pace):
    if 'lead' in step:
        return step['lead']
    if pace=='fixed':
        return 1.1
    return round((1.05 if first else .42)*PACES[pace],3)


ACTIVE="""n=>n.getClientRects().length && getComputedStyle(n).visibility!=='hidden' &&
    (n.getAttribute('aria-busy')==='true' || !n.hasAttribute('aria-valuenow') ||
    Number(n.getAttribute('aria-valuenow'))<Number(n.getAttribute('aria-valuemax')||100))"""


def busy(page):
    return page.locator('[aria-busy=true],[role=progressbar]').evaluate_all('ns=>ns.some('+ACTIVE+')')


def settle(page):
    """Bound the off-camera wait for async layout and busy indicators."""
    return page.evaluate("""async ()=>{
        let last='',stable=0;
        for(let i=0;i<25;i++){
            await new Promise(r=>setTimeout(r,80));
            const main=document.querySelector('main,article')||document.body;
            const key=[location.pathname,main.scrollHeight,main.innerText.length].join('|');
            const busy=[...main.querySelectorAll('[aria-busy=true],[role=progressbar]')]
                .some("""+ACTIVE+""");
            stable=key===last && !busy ? stable+1 : 0;
            if(stable>=2)return true;
            last=key;
        }
        return false;
    }""")


def visible_content(target):
    """Count visible material only. Do not store source text or field values."""
    return target.evaluate(r"""el=>{
        const area=el.closest('pre') || (el===document.body ?
            document.querySelector('main,[role=main],article') || el : el);
        const visible=r=>r.width>0 && r.height>0 && r.bottom>0 && r.top<innerHeight &&
            r.right>0 && r.left<innerWidth;
        const rows=new Set();
        let words=0, complexity=0, chart_marks=0;
        const walker=document.createTreeWalker(area,NodeFilter.SHOW_TEXT);
        const range=document.createRange();
        for(let node=walker.nextNode();node && words<200;node=walker.nextNode()){
            const parent=node.parentElement;
            if(!node.data.trim() || parent.closest('script,style,nav,footer,[data-showflow-private]') ||
                getComputedStyle(parent).visibility!=='visible') continue;
            range.selectNodeContents(node);
            const rects=[...range.getClientRects()];
            const shown=rects.filter(visible).length;
            if(!shown) continue;
            words+=Math.ceil(node.data.trim().split(/\s+/).length*shown/rects.length);
            if(parent.closest('pre')) {
                for(const r of rects.filter(visible)) rows.add(Math.round(r.top));
                complexity+=(node.data.match(/[(){}\[\]:=]/g)||[]).length;
            }
        }
        for(const chart of [area,...area.querySelectorAll('svg,canvas,[role=img]')]){
            if(!chart.matches('svg,canvas,[role=img]')) continue;
            const r=chart.getBoundingClientRect();
            if(!visible(r) || r.width<180 || r.height<100) continue;
            chart_marks+=Math.max(1,chart.querySelectorAll('path,rect,circle,line,text').length);
        }
        return {words,lines:Math.max(1,rows.size),complexity,chart_marks};
    }""")
