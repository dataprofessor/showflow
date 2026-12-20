"""Local JSONL interface for a human or external planner."""
import json
if __package__:
    from .privacy import clean
else:
    from privacy import clean
from pathlib import Path
from urllib.parse import urlsplit


class StaleTarget(Exception):
    """Raised only before an action is dispatched."""


def observe(page, reason=None):
    state = page.evaluate("""() => ({
        title: document.title,
        controls: Array.from(document.querySelectorAll(
            'h1,h2,button,input,a[href],select,textarea,[role=button]'))
          .filter(e=>e.getClientRects().length && !e.closest("[data-showflow-private]") && !e.querySelector("[data-showflow-private]"))
          .slice(0,120).map(e=>({
            tag:e.tagName,
            name:(e.getAttribute('aria-label') || e.innerText || e.placeholder || '').slice(0,90),
            id:e.id, href:e.getAttribute('href')?.split(/[?#]/)[0]
          }))
    })""")
    return clean(dict(event='observe',path=urlsplit(page.url).path,reason=reason,**state))


def execute(page, plan, steps, output, perform, interactive=False):
    if interactive and plan.get('intent'):
        if __package__:
            from .director import drive
        else:
            from director import drive
        return drive(page,plan,steps,output,perform)
    accepted = []
    reason = None
    if interactive:
        print(json.dumps(observe(page)),flush=True)
    for step in steps:
        try:
            perform(step)
        except StaleTarget as exc:
            if not interactive:
                raise
            # Request a replacement only when no operation has taken place.
            reason = str(exc)
            image = output.with_suffix('.recovery.jpg')
            page.screenshot(path=str(image),quality=75)
            event = observe(page,reason)
            event['screenshot'] = str(image)
            print(json.dumps(event),flush=True)
            continue
        accepted.append(step)
        reason = None
        if interactive:
            print(json.dumps(observe(page)),flush=True)
    if reason:
        raise StaleTarget(reason)
    if interactive:
        path = output.with_suffix('.accepted.json')
        path.write_text(json.dumps(clean(dict(plan,steps=accepted)),indent=2))
