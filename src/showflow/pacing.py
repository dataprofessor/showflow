"""Timing decisions run on the output clock, independently of browser delays."""
import re

PACES={'adaptive':1.,'brisk':.78,'natural':1.,'guided':1.32}


def timing(step,geometry,elapsed,pace):
    if pace=='fixed':
        return dict(hold=step.get('hold',1.65),reason='explicit' if 'hold' in step else 'fixed')
    rate=PACES[pace]
    caption=step.get('caption','')
    words=len(caption.split())
    code=sum(len(s.split()) for s in re.findall(r'`([^`]+)`',caption))
    # The caption is visible during the approach. New page content is not.
    remaining=(.6+words/3.1+code*.24)*rate-elapsed
    action=step['action']
    if geometry.get('role')=='code' and action in ('scroll','show'):
        reason='code'
        seconds=min(8,2.3+.4*geometry.get('lines',1)+.055*geometry.get('words',0))
    elif geometry.get('navigation'):
        reason,seconds='new page',1.65
    elif action in ('scroll','show'):
        reason='reading'
        seconds=min(6,1.45+geometry.get('words',0)/4.5)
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
