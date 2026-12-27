if __package__:
    from .caption_content import plain
else:
    from caption_content import plain
if __package__:
    from .browser_runtime import launch_checked
    from .privacy import scrub, clean
    from . import keysound
    from .credentials import child_env
    from . import polish
    from . import pacing
else:
    from browser_runtime import launch_checked
    from privacy import scrub, clean
    import keysound
    from credentials import child_env
    import polish
    import pacing
import argparse
if __package__:
    from .page_fit import FIT
    from .targets import measure
    from .preferences import STYLES, apply_preset, THEMES, appearance_flags, project_output, page_zoom
else:
    from page_fit import FIT
    from targets import measure
    from preferences import STYLES, apply_preset, THEMES, appearance_flags, project_output, page_zoom
if __package__:
    from .toolbar import Toolbar, HEIGHT
    from .project import Project
else:
    from toolbar import Toolbar, HEIGHT
    from project import Project
if __package__:
    from .instructions import compile_plan
    from .gestures import type_text, settings, aim, scroll, parking_point, scroll_entry
else:
    from instructions import compile_plan
    from gestures import type_text, settings, aim, scroll, parking_point, scroll_entry
import math
import json
import shutil
import sys
import tempfile
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect, TimeoutError as PlaywrightTimeout
if __package__:
    from .feedback import StaleTarget, execute
    from .capture import Capture
    from .pipeline import Pipeline, PRESETS, encoder_args, sprites
else:
    from feedback import StaleTarget, execute
    from capture import Capture
    from pipeline import Pipeline, PRESETS, encoder_args, sprites

POINTER = Path(__file__).with_name('cursor.js').read_text()
EDITING = """() => {
    const e=document.activeElement;
    return e.isContentEditable || e.matches('textarea,input:is([type=text],[type=search],[type=email],[type=url],[type=tel],[type=password],:not([type]))');
}"""


def pause(page, cap, frame, duration):
    # Playwright hides the native caret in screenshots by default. Alternate
    # otherwise identical anchors so a reading pause doesn't freeze the caret.
    if duration <= .5 or not page.evaluate(EDITING):
        cap.hold(frame,duration)
        return
    off = cap.add(page.screenshot(type='jpeg',quality=94,caret='hide'))
    if isinstance(cap,Pipeline):
        cap.register(off)
    elif hasattr(cap,'cursor_samples'):
        cap.cursor_samples[off]=cap.cursor_samples.get(frame)
    while duration > 0:
        for image in (frame,off):
            if duration <= 0:
                break
            cap.hold(image,min(.5,duration))
            duration -= .5


def ready(page, plan):
    if getattr(page,'_recorder_restore',False):
        page.evaluate('''()=>{const s=document.documentElement.style; window.__recorderZoom??=[s.getPropertyValue('zoom'),s.getPropertyPriority('zoom')]}''')
    requested = page_zoom(plan.get('zoom',1))
    cached = page.evaluate("window.__sfPageFit") if requested == 'auto' else None
    page._zoom = (cached or 1) if requested == 'auto' else requested
    page.evaluate("z=>document.documentElement.style.setProperty('zoom',z,'important')",
                  page._scale * page._zoom)
    if plan.get('hide'):
        page.add_style_tag(content=plan['hide']+'{display:none!important}')
    page.evaluate("""async () => {
      await Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,1800))]);
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    }""")
    if requested == 'auto' and cached is None:
        page._zoom = page.evaluate(FIT, page._scale)
    page.evaluate(POINTER,[*getattr(page,'_tour_xy',[480*page._scale,380*page._scale]),page._scale,
                           plan.get('cursor_style','mac'),getattr(page,'_layered',False)])
    if not getattr(page,'_accelerated',False) and plan.get('cursor_size'):
        page.evaluate("n=>window.__tourCursor.magnify(n)",plan['cursor_size'])


def locate(page, spec):
    if hasattr(spec,'evaluate'):
        return spec
    if isinstance(spec, str):
        return page.locator(spec)
    if 'text' in spec:
        return page.get_by_text(spec['text'], exact=True)
    return page.get_by_role(spec['role'], name=spec['name'], exact=True)


DEFAULT_CURSOR_SPEED = 0.5


def cursor_speed(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError('cursor_speed must be a number')
    speed = float(value)
    if not 0.05 <= speed <= 5:
        raise ValueError('cursor_speed must be between 0.05 and 5')
    return speed


def travel_time(distance, speed):
    # Short corrections need less time than crossing the viewport.
    return (0.12 + 0.40 * math.sqrt(distance / 800)) / speed


def trajectory(x0, y0, x, y, scale, speed, fps, curve=.045, overshoot=0, approach=0):
    distance = math.hypot(x-x0, y-y0)
    if distance <= 2:
        return
    count = max(1, round(travel_time(distance/scale, speed) * fps))
    for index in range(1, count+1):
        t = index / count
        # A faster initial reach leaves time for visual feedback near the target.
        phase=t+max(0,min(.4,approach))*t*(1-t)
        u=phase**3*(10+phase*(-15+6*phase))
        # A quadratic Bezier arc with optional end correction in CSS pixels.
        bend = 4*u*(1-u)*curve*(1.24-.48*u)*min(1,distance/(180*scale))
        # A small corrective submovement after long reaches. Never jitter at rest.
        extra=0
        if distance>90*scale and .68<t<1:
            extra=min(overshoot*scale/distance,.025)*math.sin(math.pi*(t-.68)/.32)**2
        if approach and .58<t<1:
            bend+=math.copysign(1,curve)*min(3*scale/distance,.009)*math.sin(math.pi*(t-.58)/.42)**2 if curve else 0
        yield (x0+(x-x0)*(u+extra)-(y-y0)*bend,
               y0+(y-y0)*(u+extra)+(x-x0)*bend)


def glide(page, x, y, speed, cap, opts):
    # Render on the video clock. A slow compositor must never skip a position.
    x0, y0 = page.evaluate("() => [window.__tourCursor.x,window.__tourCursor.y]")
    samples = 0
    points=list(trajectory(x0, y0, x, y, page._scale, speed, cap.fps, opts["curve"], opts["overshoot"], opts.get("approach",0)))
    if isinstance(cap,Pipeline) and points:
        cap.move(page,[(max(0,min(cap.viewport['width']-1,a)),max(0,min(cap.viewport['height']-1,b))) for a,b in points],selecting=opts.get('dragging',False))
        page._tour_xy=[x,y]
        return len(points)
    # The cursor is a separate output layer. Reuse an unchanged backdrop
    # only for short runs over the same element, never for a drag or live page.
    fast=(opts.get('fast') and not opts.get('dragging') and hasattr(cap,'cursor_overrides')
          and pacing.pause_kind(page,'auto')=='static')
    probe=None
    if fast:
        probe=page.evaluate_handle("""()=>{
            const s={node:null};
            s.observer=new MutationObserver(records=>{
                if(records.some(r=>r.target!==window.__tourCursor.host)) s.dirty=true;
            });
            s.observer.observe(document.documentElement,{attributes:true,childList:true,
                characterData:true,subtree:true});
            return s;
        }""")
    try:
        for px,py in points:
            px=max(0,min(cap.viewport['width']-1,px))
            py=max(0,min(cap.viewport['height']-1,py))
            page.mouse.move(px,py)
            if fast:
                kind,changed=probe.evaluate("""s=>{
                    const c=window.__tourCursor, node=document.elementFromPoint(c.x,c.y);
                    const changed=s.dirty || node!==s.node || document.getAnimations().some(a=>a.playState==="running");
                    s.node=node; s.dirty=false;
                    return [c.kind,changed];
                }""")
                cap.cursor_overrides[len(cap.timeline)]=(round(px),round(py),kind)
            if not fast or changed or samples%8==0 or samples==len(points)-1:
                frame=page.screenshot(type='jpeg',quality=94,caret='initial',timeout=10000)
                i=cap.add(frame)
                if hasattr(cap,'cursor_samples'):
                    cap.cursor_samples[i]=(round(px),round(py),kind if fast else page.evaluate('window.__tourCursor.kind'))
            cap.hold(i,1/cap.fps)
            samples+=1
    finally:
        if probe:
            probe.evaluate('s=>s.observer.disconnect()')
            probe.dispose()
    page._tour_xy=[x,y]
    return samples


def change_page_zoom(page, plan, cap, anchor):
    """Capture explicit layout changes on the video clock, including the return."""
    initial=page._zoom
    target=plan['zoom']
    if initial==target:
        return 0
    count=round(cap.fps*min(2,max(.9,abs(math.log(target/initial))*2.8)))
    # Responsive Vega charts can recalculate their width from fractional CSS
    # pixels during a zoom. Use the browser layout grid between exact endpoints.
    chart=page.evaluate("!!document.querySelector('svg .mark-rect.role-mark, .vega-embed svg, [data-testid=stVegaLiteChart] svg')")
    for n in range(1,count+1):
        amount=(1-math.cos(math.pi*n/count))/2
        value=initial*(target/initial)**amount
        if chart and n<count:
            value=max(min(initial,target),min(max(initial,target),round(value*128)/128))
        page.evaluate("""z=>{
            document.documentElement.style.setProperty('zoom',z,'important');
            const cursor=window.__tourCursor;
            cursor.host.style.setProperty('zoom',1/z,'important');
            cursor.paint();
        }""",value*page._scale)
        cap.hold(anchor(),1/cap.fps)
    ready(page,plan)
    return count


def run_step(page, plan, step, cap, workspace=None, *, guard=None):
    start = monotonic()
    chapter = cap.key_start = cap.elapsed
    cap.keystrokes = []
    samples = 0
    if step.get('hold')=='auto':
        step={k:v for k,v in step.items() if k!='hold'}
    action = step['action']
    verify_click = action == 'click' and guard is not None and guard.enabled
    geometry={'action':action}
    if 'capture_speed' in plan:
        step=dict(step,capture_speed=step.get('capture_speed',plan['capture_speed']))
    opts = settings(plan,step,len(cap.chapters))
    opts['fast']=step.get('capture_speed')=='fast'
    scroll_frames = 0
    speed = cursor_speed(step.get('cursor_speed',plan.get('cursor_speed',DEFAULT_CURSOR_SPEED)))
    speed*=dict(instructor=.88,energetic=1.25).get(opts['profile'],1)
    if 'from_path' in step and urlsplit(page.url).path != step['from_path']:
        raise StaleTarget("Unexpected source page")
    if cap.captions and not plan.get('optional_captions') and not plain(step.get('caption','')).strip():
        raise ValueError('Supply a single-line caption')
    requested = page_zoom(step.get('zoom', plan.get('zoom', 1)))
    factor = requested
    if requested == 'auto':
        factor = page.evaluate("window.__sfPageFit") or page._zoom
    plan = dict(plan, zoom=factor)
    def anchor():
        i=cap.add(page.screenshot(type='jpeg',quality=94,timeout=10000,caret='initial',style=':focus { caret-animation: manual !important }'))
        if hasattr(cap,'cursor_samples'):
            cap.cursor_samples[i]=page.evaluate('''()=>{const c=window.__tourCursor;
                return !c || c.hidden ? null : [Math.round(c.x),Math.round(c.y),c.kind]}''')
        return i
    if isinstance(cap,Pipeline):
        anchor=cap.snapshot
    cap.toolbar.sync(page)
    if workspace and step.get('surface') == 'terminal':
        workspace.reveal_terminal(page,cap,speed,opts,step)
    zoom_frames=change_page_zoom(page,plan,cap,anchor)
    target = locate(page,step['target'])
    fallback = False
    try:
        target.wait_for(state='visible', timeout=1600 if 'fallback' in step else None)
    except PlaywrightTimeout:
        if 'fallback' not in step:
            raise StaleTarget('Target missing') from None
        fallback = True
        target = locate(page,step['fallback'])
        try:
            target.wait_for(state='visible')
        except PlaywrightTimeout:
            raise StaleTarget('Fallback missing') from None
    if action in ("type", "fill") and (scrub(step["value"]) != step["value"] or
            target.evaluate("el=>el.type==='password' || !!el.closest('[data-showflow-private]')")):
        raise ValueError("Do not enter credentials or type in protected fields while recording")
    pace='adaptive' if step.get('auto_timing') else plan.get('pace','fixed')
    if action=='show' and not step.get('overview') and not target.evaluate('''el=>{
        const r=el.getBoundingClientRect();
        return r.top>=0 && r.bottom<=innerHeight && r.left>=0 && r.right<=innerWidth;
    }'''):
        action=geometry['action']='scroll'
    if action not in ('scroll','show'):
        target.scroll_into_view_if_needed()
    found = monotonic()
    lead = anchor()
    initial=pacing.lead(step,not cap.chapters,pace)
    pause(page,cap,lead,initial)
    if workspace and step.get('launch'):
        if step['surface']!='terminal':
            raise ValueError('Launch only in the workspace terminal')
        if __package__:
            from .presenter import fit_panel
        else:
            from presenter import fit_panel
        samples+=fit_panel(page,cap,target,step,speed,opts,geometry)
        frames,clicked=workspace.focus_terminal(page,cap,speed,opts)
        samples+=frames
        geometry.update(action='terminal_click',click_time=clicked-chapter,typing_start=cap.elapsed-chapter)
        workspace.launch(page,cap,opts['hide'])
    # Chromium auto-scrolls when a drag starts close to the viewport edge.
    if action=='select' and target.evaluate("""el=>{
        const r=el.getBoundingClientRect();
        return r.top<innerHeight*.09 || r.bottom>innerHeight*.91
    }"""):
        entry=scroll_entry(target)
        if entry:
            samples+=glide(page,*entry,speed,cap,opts)
        if scroll_entry(target):
            raise StaleTarget("Cannot scroll the selection panel")
        scroll_frames=scroll(page,target,cap,opts['scroll_speed'],anchor,plan.get('scroll_style','trackpad'))
    region=None
    if workspace and step.get('surface')=='editor' and action=='hover':
        if __package__:
            from .editor_selection import bounds,drag,fit_sidebar,SelectionMiss
            from .presenter import fit_panel,infer,type_edit
        else:
            from editor_selection import bounds,drag,fit_sidebar,SelectionMiss
            from presenter import fit_panel,infer,type_edit
        lines=target.evaluate(r"""el=> {
            if(!el.matches('.view-line'))return [];
            const rows=[...el.closest('.view-lines').querySelectorAll('.view-line')]
                .sort((a,b)=>a.getBoundingClientRect().top-b.getBoundingClientRect().top);
            return rows.slice(rows.indexOf(el)).map(r=>r.textContent.replace(/\u00a0/g,' '));
        }""")
        step=infer(step,lines)
        samples+=fit_panel(page,cap,target,step,speed,opts,geometry)
        samples+=fit_sidebar(page,cap,target,step,speed,opts,geometry)
        region=bounds(target,step)
        if 'replace_with' in step and not region:
            raise ValueError('The edit requires an exact visible selection')
    if region:
        for attempt in range(2):
            try:
                samples+=drag(page,cap,region,speed/(1+.35*attempt),opts)
                break
            except SelectionMiss:
                if attempt:
                    raise
                geometry['selection_retry']=True
                page.wait_for_timeout(180)
                region=bounds(target,step)
                if not region:
                    raise
        geometry.update(measure(target),event=cap.elapsed-chapter,action='code_selection',
                        selected_characters=region['count'],selected_lines=region['rows'],
                        box=region['box'],element=region['box'],context=region['context'],role='code')
        if region.get('park') and step.get('park_after',opts['park']):
            samples+=glide(page,*region['park'],speed,cap,dict(opts,overshoot=0,approach=.12))
            geometry['parked']=True
        if 'replace_with' in step:
            type_edit(page,cap,step,workspace.verified[0],step.get('typing_speed',plan.get('typing_speed') or 105))
            geometry['saved']=True
    elif action == 'scroll':
        entry = scroll_entry(target)
        if entry:
            samples += glide(page,*entry,speed,cap,opts)
            cap.hold(anchor(),.18)
        geometry['wrong_panel']=bool(scroll_entry(target))
        if geometry['wrong_panel']:
            raise StaleTarget("The pointer could not reach the intended scroll panel")
        scroll_start = cap.elapsed
        scroll_frames = scroll(page,target,cap,opts['scroll_speed'],anchor,step.get('scroll_style',plan.get('scroll_style','trackpad')),step.get('delta'))
        geometry['scroll_verified'] = scroll_frames > 0
        if not step.get('overview') and 'delta' not in step:
            expect(target).to_be_in_viewport()
        geometry.update(measure(target),event=cap.elapsed-chapter,scroll_start=scroll_start-chapter)
    elif action=='show':
        if not step.get('overview') and 'delta' not in step:
            expect(target).to_be_in_viewport()
        geometry.update(measure(target),event=cap.elapsed-chapter)
    elif action in ('click','fill','press','type','hover','double_click','triple_click','right_click','drag','select','shake'):
        focused = action in ('type','fill','press') and target.evaluate('e=>document.activeElement===e')
        pos = None
        if not focused:
            target.scroll_into_view_if_needed()
            offset = opts['offset'] if action=='click' else (0,0)
            x,y,pos = aim(target,offset,step.get('position'))
            geometry['before']=measure(target)['element']
            # Smaller targets need a little more time for fine positioning.
            w,h=geometry['before'][2:]
            extent=min(w*1920,h*1080)
            precision=max(0,min(1,(48-extent)/36))
            reach=dict(opts,approach=min(.4,opts['approach']*(1+.3*precision)),
                       overshoot=min(opts['overshoot'],extent*.08))
            samples += glide(page,x,y,speed/(1+.15*precision),cap,reach)
            target.hover(position=pos)
            if workspace and step.get("tooltip"):
                tip=page.locator("#vg-tooltip-element:visible")
                for value in step['tooltip']:
                    expect(tip).to_contain_text(value,timeout=4500)
                geometry['tooltip']=tip.inner_text()
                geometry['tooltip_box']=measure(tip)['element']
            hovered=anchor()
            cap.hold(hovered,opts['hesitation'])
        geometry.update(measure(target),event=cap.elapsed-chapter)
        # Hovering can replace controls. Never redirect input to a replacement.
        if hasattr(page, '_sf_validate'):
            try:
                page._sf_validate(target)
            except StaleTarget as exc:
                raise ValueError("Target changed during approach. Stop this take.") from exc
        if action=='press' and '+' in step['key']:
            geometry['shortcut']=step['key']
        if action in ('click','double_click','triple_click','right_click'):
            if verify_click:
                expected = locate(page, step['expect']) if 'expect' in step else None
                guard.before_click(page, target, expected,
                                   check_text=expected is None and 'path' not in step)
            old_url=page.url
            target.click(position=pos, delay=opts['press_ms'],
                         button='right' if action=='right_click' else 'left',
                         click_count={'double_click':2,'triple_click':3}.get(action,1))
            geometry['navigation']=page.url!=old_url or ('path' in step and step['path']!=urlsplit(old_url).path)
            if (page.url!=old_url or ('path' in step and step['path']!=urlsplit(old_url).path)) and plan.get('loading',True):
                cap.toolbar.loading(cap,hovered)
        elif action in ('type','fill','press'):
            if opts['hide'] and action!='press':
                page.evaluate("window.__tourCursor.hide()")
            if action=='type':
                # Timestamp each sound at the start of its actual post-key image.
                # Screenshot latency must not become a lead in the audio track.
                def on_key(group, duration):
                    image = anchor()
                    cap.keystrokes.append([round(cap.elapsed-cap.key_start, 5), group])
                    cap.hold(image, max(1/cap.fps, duration))

                type_text(target,step,step.get('typing_speed',plan.get('typing_speed',65)),len(cap.chapters),on_key)
                if 'result' in step:
                    expect(target).to_have_value(step['result'])
            elif action=='fill':
                target.fill(step['value'])
                expect(target).to_have_value(step['value'])
            else:
                if step['key']=='Enter' and opts['profile']=='instructor':
                    cap.hold(anchor(),.4)
                    geometry['event']=cap.elapsed-chapter
                keysound.mark(cap,step['key'])
                target.press(step['key'])
        elif action in ('drag','select'):
            dest = locate(page,step.get('to',step['target']))
            expect(dest).to_be_in_viewport()
            dx,dy,_ = aim(dest,position=step.get('end_position'))
            if step.get('cue_s') is not None:
                extra=step['cue_s']+.2-(cap.elapsed-chapter)
                if extra>0:
                    pacing.reading_pause(page,cap,anchor(),extra,anchor,geometry,
                                         step.get('pause_mode',plan.get('pause_mode','auto')))
            page.mouse.down()
            try:
                if action=='drag':
                    target.evaluate("el=>window.__tourCursor.drag(el)")
                samples += glide(page,dx,dy,speed,cap,dict(opts,curve=0,overshoot=0,dragging=True))
                page.mouse.move(dx,dy)
            finally:
                page.mouse.up()
                page.evaluate("window.__tourCursor?.release()")
        elif action=='shake':
            for i in range(1,cap.fps+1):
                t=i/cap.fps
                page.mouse.move(x+cap.scale*44*math.sin(t*10*math.pi),y)
                page.evaluate("s=>window.__tourCursor.magnify(s)",1+2*math.sin(t*math.pi)**2)
                cap.hold(anchor(),1/cap.fps)
                samples+=1
    else:
        raise ValueError(action)
    dispatched = monotonic()
    if 'selected_text' in step:
        geometry['selection_at']=cap.elapsed-chapter
        selection = page.evaluate('getSelection().toString()')
        if selection.strip() != step['selected_text']:
            raise ValueError('Text selection differed from the expected text')
    if 'path' in step:
        page.wait_for_url(lambda u: urlsplit(u).path == step['path'],wait_until='domcontentloaded')
    if 'expect' in step:
        locate(page,step['expect']).wait_for(state='visible')
    if verify_click:
        if 'path' in step and urlsplit(guard.click_url).path == step['path']:
            guard.reject("Expected path was already current before the click")
        if 'expect' in step:
            guard.check_result_change(page, expected)
    if action not in ('scroll','show'):
        ready(page,dict(plan, zoom=requested))
    if pace == 'adaptive' or (pace!='fixed' and action not in ('type','fill','press')):
        if pace == 'adaptive':
            if __package__:
                from .observation import wait_stable
            else:
                from observation import wait_stable
            geometry['observation'] = wait_stable(page)
            geometry['settled'] = geometry['observation']['stable']
        else:
            geometry['settled']=pacing.settle(page)
        if action in ('scroll','show'):
            geometry.update(measure(target))
            if pace != 'adaptive' or workspace:
                geometry.update(target.evaluate(r'''el=>{
                    const node=el.closest('pre')||el; const s=(node.innerText ?? node.textContent ?? '').trim();
                    return {lines:s.split(/\n/).length,words:s.split(/\s+/).filter(Boolean).length};
                }'''))

    reading=action in ('scroll','show') and not step.get('launch')
    passive_click=(action=='click' and not geometry.get('navigation') and
                   not step.get('expect') and target.count()==1 and target.is_visible())
    code_hover=(not region and action=='hover' and workspace and step.get('surface')=='editor')
    park=step.get('park_after',opts['park'] if reading or passive_click or code_hover else False)
    if park and not geometry.get('tooltip') and not step.get('tooltip'):
        point=parking_point(page,target,park)
        if point:
            cap.hold(anchor(),.42 if code_hover else .2)
            samples+=glide(page,*point,speed,cap,dict(opts,overshoot=0,approach=.15))
            geometry['parked']=True
    cap.toolbar.sync(page)
    geometry['busy']=pacing.busy(page)
    if workspace and step.get('launch'):
        # The launch command and server URL occupy the first few terminal rows.
        rows=target.locator('.xterm-helper-textarea')
        if rows.count():
            geometry['box'][3]=min(geometry['box'][3],measure(rows.first)['box'][3]*7)
        geometry['role']='terminal'
        geometry['event']=geometry['click_time']
        geometry['words']=len(('streamlit run '+workspace.app_file).split())
    if not workspace:
        geometry['page_zoom'] = page._zoom
    if not workspace and pace == 'adaptive' and action in ('scroll', 'show'):
        geometry.update(pacing.visible_content(target))
    last = anchor()
    settled=cap.elapsed-chapter
    timing=pacing.timing(step,geometry,settled,pace)
    if 'teaching_budget' in step:
        read,result=step['teaching_budget']
        minimum=max(result,read-settled)
        if minimum>timing['hold']:
            timing.update(hold=minimum,reason='teaching')
    geometry['auto_hold'] = 0 if 'hold' in step else timing['hold']
    geometry['settled_at']=settled
    mode=step.get('pause_mode',plan.get('pause_mode','auto'))
    kind=geometry['pause_mode']=pacing.pause_kind(page,mode)
    if step.get('audio_s'):
        if __package__:
            from .lesson import sync_mode
        else:
            from lesson import sync_mode
        mode=sync_mode(dict(step,geometry=geometry),'scene')
        start={'scene':0,'settled':settled,'action':geometry.get('event',0)}[mode]
        if step.get('cue_s') is not None:
            start=geometry['selection_at']-step['cue_s']
        tail=step['tail_s']
        if step['sync']=='auto' and plan.get('pace')=='adaptive':
            tail=max(tail,.6)
        need=max(.18,start)+step['audio_s']+tail-settled
        if need>timing['hold']:
            timing.update(hold=need,reason='measured narration')
            if 'hold' not in step:
                geometry['auto_hold']=need
    elif kind=='live' and step.get('speech_budget',0)>timing['hold']:
        geometry['auto_hold']=timing['hold']=step['speech_budget']
        timing['reason']='live narration'
    if mode=='auto' and kind=='static' and page.evaluate(EDITING) and not geometry.get('busy'):
        pause(page,cap,last,timing['hold'])
    else:
        pacing.reading_pause(page,cap,last,timing['hold'],anchor,geometry,kind)
    cap.chapters.append((chapter,cap.elapsed,step.get('caption','') if cap.captions else ''))
    return dict(timing=dict(lead=initial,**timing),geometry=geometry,action=action, zoom_frames=zoom_frames, settled=settled, zoom=page._zoom, **(dict(entry=entry,scroll_start=scroll_start) if action=="scroll" else {}), cursor_frames=samples, scroll_frames=scroll_frames, cursor_speed=speed, fallback=fallback, locate_s=found-start, action_s=dispatched-found,
                verify_s=monotonic()-dispatched, video_start=chapter,video_end=cap.elapsed)


def run(plan, steps, output, insecure=False, interactive=False, review=False, workspace=None):
    start = monotonic()
    plan=apply_preset(plan)
    teaching=plan.pop('teaching_plan',None)
    observed=[]
    if teaching:
        if __package__:
            from .continuity import evaluate, capture_observation
        else:
            from continuity import evaluate, capture_observation
    if __package__:
        from .privacy import Privacy
        from .evidence import Guard, origin, sidecar
    else:
        from privacy import Privacy
        from evidence import Guard, origin, sidecar
    guard = Guard(plan.get("authenticity", "strict"))
    if not workspace and guard.enabled:
        origin(plan["url"])
    plan['keyboard_volume']=keysound.volume(plan.get('keyboard_volume',keysound.DEFAULT))
    if workspace and plan.get('os','mac')=='mac':
        from datetime import datetime
        plan.setdefault('background','tide')
        clock=datetime.now().astimezone().strftime('%a %-d %b  %H:%M')
    if plan.get('pace','fixed') not in (*pacing.PACES,'fixed'):
        raise ValueError('Choose brisk, natural, guided or fixed pacing')
    report = dict(preset=plan.get("preset"),steps=[],cursor_speed=cursor_speed(plan.get('cursor_speed',DEFAULT_CURSOR_SPEED)),status='running')
    accelerated = (not interactive and isinstance(steps,list)
                   and plan.get('pipeline','auto')!='classic'
                   and all(s.get('action') in ('click','hover','scroll','show') for s in steps))
    style=plan.get('cursor_style','auto')
    if style=='auto':
        style=plan.get('os','mac')
    if style not in ('mac','ubuntu'):
        raise ValueError('Unknown cursor style')
    if plan.get('typing_speed') is not None and not 1<=plan['typing_speed']<=400:
        raise ValueError('typing_speed must be 1 to 400 words per minute')
    plan=dict(plan,cursor_style=style)
    report.update(cursor_style=style,scroll_style=plan.get('scroll_style','trackpad'))
    if accelerated:
        plan=dict(plan,steps=steps)
    if plan.get('render_profile')=='preview':
        plan=dict(plan,resolution='1080p',fps=30)
    resolution = plan.get('resolution','1080p')
    scale = {'1080p':1, '4k':2}[resolution]
    report['resolution'] = resolution
    fps = plan.get('fps',60)
    if fps not in (30,60):
        raise ValueError('fps must be 30 or 60')
    report['fps'] = fps
    theme=plan.get('theme','system')
    if theme not in THEMES:
        raise ValueError('theme must be light, dark or system')
    report.update(theme=theme,zoom=page_zoom(plan.get('zoom',1)))
    log = output.with_suffix('.json')
    def save():
        log.write_text(json.dumps(report,indent=2))
    with tempfile.TemporaryDirectory() as tmp:
        cap = Pipeline(tmp,scale,fps,plan,review) if accelerated else Capture(tmp,scale,fps)
        report['pipeline']='parallel' if accelerated else 'classic'
        if accelerated:
            report.update(encoder=cap.args[1],profile=cap.profile)
        else:
            profile=plan.get('render_profile','quality')
            cap.args=encoder_args(plan.get('encoder','cpu'),PRESETS[profile],scale,fps)
            report.update(encoder=cap.args[1],profile=profile)
        cap.toolbar=Toolbar(cap,plan)
        classic_camera=not accelerated and (plan.get('camera',1)!=1 or
            isinstance(steps,list) and any(s.get('camera',1)!=1 for s in steps))
        # In camera mode the screencast also records clean frames. Keep native
        # cursor magnification for explicit shake demonstrations.
        separate=classic_camera and not (isinstance(steps,list) and any(s.get('action')=='shake' for s in steps))
        if separate:
            cap.cursor_samples={}
        if plan.get('project') or classic_camera:
            cap.project=Project(output if plan.get('project') else Path(tmp)/'local.mp4',cap,plan,accelerated or separate)
            if plan.get('project'):
                report['project']=cap.project.root.name
            if accelerated and cap.cache is None:
                cap.cache=cap.project.root/'cache'
                cap.cache.mkdir()
        report.update(**vars(cap.layout),os=cap.toolbar.os,browser_frame=cap.toolbar.style,captions=cap.captions,caption_style=cap.caption_style,caption_design=cap.caption_design,**cap.caption_effects,badge_color=cap.badge_color,caption_text_transparency=cap.caption_text_transparency,caption_transparency=cap.caption_transparency,caption_font=cap.caption_font,caption_align=cap.caption_align,viewport=cap.viewport)
        try:
            with sync_playwright() as w:
                browser,report['browser_info'] = launch_checked(w)
                cap.toolbar.setup(browser)
                if workspace:
                    workspace.engine=w.chromium
                    page=workspace.open(browser,cap,plan,steps[0])
                    cap.setup(browser,page,POINTER)
                    report['effective_theme']=plan['theme']
                else:
                    page = browser.new_page(viewport=cap.viewport,ignore_https_errors=insecure,
                                            color_scheme=None if theme=='system' else theme)
                    report['effective_theme']=page.evaluate("matchMedia('(prefers-color-scheme: dark)').matches ? 'dark':'light'")
                    if accelerated:
                        cap.setup(browser,page,POINTER)
                    page._accelerated=accelerated
                    page._layered=accelerated or separate
                    if separate:
                        for style_name in ('mac','ubuntu'):
                            cap.project.atlas(style_name,sprites(browser,POINTER,scale,style_name))
                    page._scale = scale
                    page.set_default_timeout(plan.get('timeout_ms',25000))
                    page.add_init_script(script=Privacy(**plan.get("privacy", {}))._script())
                    guard.attach(page)
                    page.goto(plan['url'],wait_until='domcontentloaded')
                    guard.inspect(page)
                    locate(page,plan.get('ready','body')).wait_for(state='visible')
                    ready(page,plan)
                report['startup_s'] = monotonic()-start
                if not accelerated:
                    page.screencast.start(on_frame=cap.receive,size=cap.viewport,quality=93)
                try:
                    window_ids = {}
                    def perform(step):
                        nonlocal page
                        if workspace and report['steps']:
                            page=workspace.open(browser,cap,plan,step)
                        pane=None
                        standalone=getattr(page,'_standalone',False)
                        if workspace and not standalone and getattr(page,'_native',False):
                            # Measure before a terminal drag changes the return ramp’s bounds.
                            pane=page.evaluate('''() => {
                                const line = document.querySelector('.part.editor .monaco-editor .view-lines');
                                const area = line?.closest('.monaco-editor')?.querySelector('.overflow-guard');
                                if (!area) return null;
                                const r = area.getBoundingClientRect();
                                const scroll = area.querySelector('.scrollbar.vertical');
                                const right = scroll?.getBoundingClientRect().left || r.right;
                                return [r.left/innerWidth,r.top/innerHeight,right/innerWidth,r.bottom/innerHeight];
                            }''')
                        if not workspace and step.get("caption"):
                            step["caption"] = clean(step["caption"])
                        if standalone:
                            stats=page.show(cap,step,workspace)
                        else:
                            before = page.url
                            stats=run_step(page,plan,step,cap,workspace,guard=None if workspace else guard)
                        if not workspace and guard.enabled and step["action"] == "click":
                            before = guard.click_url
                        if not workspace:
                            outcome = next((k for k in ("expect", "path") if k in step), None)
                            if step["action"] == "fill" or (step["action"] == "type" and "result" in step):
                                outcome = "value"
                            if not outcome and before != page.url:
                                outcome = "URL changed"
                            if step["action"] == "click" and not outcome:
                                target = locate(page, step["target"])
                                if (not guard.enabled or not guard.was_focused) and target.count() == 1 and target.evaluate(
                                    "e => e === document.activeElement && e.matches('input,textarea,[contenteditable=true]')"
                                ):
                                    outcome = "field focused"
                            guard.observe(page, step["action"], outcome)
                            guard.require_result()
                        if workspace:
                            stats['surface']=step['surface']
                            if step['surface']=='app':
                                stats['app_zoom']=page._app_zoom
                            stats['native']=getattr(page,'_native',False)
                        delay=stats['settled']+.15 if step['action']=='scroll' else stats['zoom_frames']/fps+.2
                        shot=dict(explicit_hold=step.get("hold") not in (None,"auto"),geometry=stats["geometry"],camera=step.get('camera',plan.get('camera',1) if accelerated or classic_camera else 1),camera_delay=step.get('camera_delay',round(delay,4)))
                        if cap.keystrokes:
                            shot['keystrokes']=sorted(cap.keystrokes)
                        if workspace:
                            idx=len(report['steps'])
                            if __package__:
                                from .mission import configure
                            else:
                                from mission import configure
                            # Keep separate windows distinct when scenes are reordered offline.
                            shot['window_id']=window_ids.setdefault(workspace.window_key(step),len(window_ids))
                            shot.update(native=stats['native'],surface=step['surface'],dock_style=plan.get('dock_style','modern'))
                            if standalone:
                                shot.update(terminal_mode='standalone',window_title='Terminal',camera=1)
                            if pane:
                                shot['geometry']['editor_bounds']=pane
                            if plan.get('os','mac')=='mac' and cap.layout.browser_padding>=36:
                                shot['desktop']=['Terminal' if standalone else 'Code' if stats['native'] else ('Browser' if cap.toolbar.style=='none' else cap.toolbar.style.title()),clock]
                            if not stats['native']:
                                shot['window_title']=page.title()[:64]
                            configure(shot,steps,idx,plan.get('app_transition','mission-control'),workspace.window_key)
                        if classic_camera and shot['camera']=='smart':
                            if __package__:
                                from .camera import tracking_edit
                            else:
                                from camera import tracking_edit
                            from types import SimpleNamespace
                            prior=cap.project.shots[-1] if cap.project.shots else {}
                            shot=tracking_edit(shot,[],fps,cap.viewport,SimpleNamespace(focus=prior['focus']) if 'focus' in prior else None)
                        if plan.get('project') or classic_camera:
                            for key in ('references','adaptation','source_caption'):
                                if key in step:
                                    shot[key]=step[key]
                            cap.project.shots.append(shot)
                            cap.project.actions.append(step['action'])
                            cap.project.captions.append(step.get('caption',''))
                        if accelerated:
                            cap.submit(shot)
                        else:
                            cap.prepare(len(cap.chapters),shot,round((stats['video_end']-stats['video_start'])*fps))
                        for key in ('references','adaptation','source_caption','caption'):
                            if key in step and 'references' in step:
                                stats[key]=step[key]
                        if teaching:
                            observed.append(capture_observation(page,step,workspace))
                            stats['observation']=observed[-1]
                        report['steps'].append(stats)
                        save()
                        if not (interactive and plan.get('intent')):
                            print(json.dumps(stats),flush=True)
                        return stats
                    execute(page,plan,steps,output,perform,interactive)
                except Exception:
                    if not getattr(page,'_standalone',False) and not page.is_closed():
                        page.screenshot(path=str(output.with_suffix('.failure.png')),timeout=4000)
                    raise
                finally:
                    if not accelerated:
                        page.screencast.stop()
                browser.close()
        except Exception as error:
            if accelerated:
                cap.abort()
            report.update(status='failed', error_type=type(error).__name__)
            save()
            raise
        finally:
            cap.close()
        if review:
            folder = output.with_suffix('.review')
            folder.mkdir(exist_ok=False)
            for i, stamp in cap.keyframes:
                shutil.copyfile(cap.root / f'{i}.jpg',folder / f'{i:06}-{stamp-start:.3f}.jpg')
        render_start=monotonic()
        report.update(browser_s=render_start-start,frames=len(cap.frames),
                      review_frames=len(cap.keyframes),playback_s=cap.elapsed)
        if not cap.timeline:
            raise ValueError('No steps')
        try:
            if plan.get('project') or classic_camera:
                if not workspace:
                    cap.project.info["evidence"] = guard.report()
                cap.project.finish()
            if classic_camera:
                if __package__:
                    from .export import export
                else:
                    from export import export
                result=export(cap.project.root,output,encoder=plan.get('encoder','cpu'),
                              profile=profile,qa=plan.get('qa',False),workers=plan.get('workers',1))
                report.update(positions=result['positions'])
                if 'qa_flags' in result:
                    report.update(qa_flags=result['qa_flags'])
            else:
                cap.render(output)
                keysound.mux(output,cap,plan['keyboard_volume'])
                report.update(positions=cap.positions)
            shift=0
            for i,step in enumerate(report['steps'],1):
                shift+=getattr(cap,'switches',{}).get(i,0)
                step['video_start']+=shift/fps
                step['video_end']+=shift/fps
            report['playback_s']+=(cap.title_frames()+shift)/fps
            if plan.get('qa') and not classic_camera:
                if __package__:
                    from .review import inspect
                else:
                    from review import inspect
                report['qa_flags']=inspect(cap,output)
            if __package__:
                from .sources import save_sources
            else:
                from sources import save_sources
            if teaching:
                report['continuity']=evaluate(teaching,observed,browser_only=not workspace)
            report['sourced_scenes']=save_sources(output,report['steps'])
            if not workspace and plan.get("provenance"):
                sidecar(output, dict(guard.report(), qa_flags=report.get("qa_flags")))
            report.update(status='complete',total_s=monotonic()-start)
            if accelerated:
                report.update(encode_s=cap.encoder_s,finish_s=monotonic()-render_start,
                              cache_hits=cap.hits,unique_frames=len(set(cap.hashes.values())))
            else:
                report.update(encode_s=monotonic()-render_start)
        finally:
            if accelerated:
                cap.abort()
            if report['status']!='complete':
                report['status']='encode failed'
            save()
        print(json.dumps({k:v for k,v in report.items() if k!='steps'}))


def main(argv=None):
    parser=argparse.ArgumentParser(prog="showflow record", description=__doc__)
    parser.add_argument('--preset',choices=STYLES)
    parser.add_argument('--workers',type=int,choices=(1,2))
    parser.add_argument('--camera',type=lambda v: v if v=='smart' else float(v))
    parser.add_argument('--pace',choices=(*pacing.PACES,'fixed'))
    parser.add_argument('--fps',type=int,choices=(30,60))
    parser.add_argument('--resolution',type=str.lower,choices=['1080p','4k'])
    parser.add_argument('--cursor-speed',type=cursor_speed,help=f'Override plan speed (0.05 to 5, Natural default {DEFAULT_CURSOR_SPEED})')
    parser.add_argument('plan',type=Path)
    keysound.flag(parser)
    appearance_flags(parser)
    polish.flags(parser)
    parser.add_argument('output',type=Path,nargs='?',help='Project directory or explicit MP4 path')
    parser.add_argument('--provenance', action='store_true', default=None)
    parser.add_argument('--interactive',action='store_true',help='Read steps on stdin and return page observations')
    parser.add_argument('--review',action='store_true',help='Save change-gated frames')
    parser.add_argument('--stdin',action='store_true',help='Read one JSON step per line instead of steps array')
    parser.add_argument('--ignore-https-errors',action='store_true')
    parser.add_argument('--render-profile',choices=PRESETS)
    parser.add_argument('--encoder')
    parser.add_argument('--cache-dir')
    parser.add_argument('--pipeline',choices=('auto','classic'))
    parser.add_argument('--browser-frame',choices=HEIGHT)
    parser.add_argument('--captions',action=argparse.BooleanOptionalAction,default=None)
    args=parser.parse_args(argv)
    plan=(compile_plan(args.plan.read_text()) if args.plan.suffix=='.txt'
          else json.loads(args.plan.read_text()))
    for key in (*polish.OPTIONS,'provenance','keyboard_volume','pace','background_image','qa','preset','camera','workers','render_profile','encoder','cache_dir','pipeline','browser_frame','os','theme','zoom','project','chrome_ui_scale','cursor_style','scroll_style','typing_speed','caption_theme','caption_style','caption_design','caption_text_transparency','caption_transparency','caption_blur','caption_fade','badge_color','caption_font','caption_align','browser_padding','background','background_theme','caption_position'):
        if getattr(args,key) is not None:
            plan[key]=getattr(args,key)
    if args.captions is not None:
        plan['captions']=args.captions
    if args.fps:
        plan['fps'] = args.fps
    if args.resolution:
        plan['resolution'] = args.resolution
    if args.cursor_speed is not None:
        plan["cursor_speed"] = args.cursor_speed
    args.output=project_output(args.output,args.plan.stem)
    print(f'Writing {args.output}',file=sys.stderr)
    if args.plan.resolve() in [args.output.with_suffix(ext).resolve() for ext in ['.json','.accepted.json','.cursor.json']]:
        parser.error('Use an MP4 output with a different stem from the plan')
    steps=(json.loads(line) for line in sys.stdin if line.strip()) if args.stdin or args.interactive else plan['steps']
    run(plan,steps,args.output,args.ignore_https_errors,args.interactive,args.review)


if __name__ == '__main__':
    main()
