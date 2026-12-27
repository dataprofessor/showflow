"""Plan continuous page-only camera moves on the output frame clock."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Shot:
    start: float
    target: float
    delay: int
    rise: int
    fall: int
    last: int
    origin: tuple = (.5,.4)
    focus: tuple = (.5,.4)

    def filter(self):
        # Perspective evaluates 'on' from 1. Fractional source coordinates avoid
        # the whole-pixel crop jumps of zoompan at low camera velocities.
        def ease(offset, duration):
            phase=f'clip((on-1-{offset})/{duration},0,1)'
            return f'((1-cos(PI*{phase}))/2)'
        zoom=str(self.start)
        if self.rise:
            zoom+=f'+({self.target-self.start:.12f})*{ease(self.delay,self.rise)}'
        if self.fall:
            zoom+=f'-({self.target-1:.12f})*{ease(self.last-self.fall,self.fall)}'
        def anchor(a,b):
            if not self.rise or a==b:
                return str(b)
            return f'({a}+({b-a})*{ease(self.delay,self.rise)})'
        edge=f'(1-1/({zoom}))'
        x=f'W*{anchor(self.origin[0],self.focus[0])}*{edge}'
        y=f'H*{anchor(self.origin[1],self.focus[1])}*{edge}'
        right=f'{x}+W/({zoom})'
        bottom=f'{y}+H/({zoom})'
        return (f",perspective=eval=frame:sense=source:interpolation=linear:"
                f"x0='{x}':y0='{y}':x1='{right}':y1='{y}':"
                f"x2='{x}':y2='{bottom}':x3='{right}':y3='{bottom}'")


def tracking_edit(edit, frames, fps, viewport, previous=None):
    """Aim once per gesture. Ignore tiny changes so a stationary page stays still."""
    width,height=viewport['width'],viewport['height']
    points=[(n,pos[:2]) for n,(_,pos) in enumerate(frames) if pos]
    moves=[n for (i,a),(n,b) in zip(points,points[1:]) if a!=b]
    meta=edit.get('geometry',{})
    # editor_camera cannot apply a pane-local shot without bounds. Do not
    # pass an invisible zoom on to the next measured selection either.
    if edit.get('native') and not meta.get('editor_bounds'):
        return dict(edit, camera=1)
    if edit.get('switch_in') or edit.get('fade_in'):
        previous=None
    speed=float(edit.get('speed',1))
    # Predict arrival using the recorded reach, excluding later parking moves.
    event=meta.get('event',len(frames)/fps*speed)/speed
    reach=[n for n in moves if n<=round(event*fps)]
    delay=0
    if reach:
        travel=(reach[-1]-reach[0])/fps
        lead=min(.28,.08+.2*travel)
        delay=max(0,reach[0]/fps-lead)*speed
    if meta.get('box'):
        x,y,w,h=meta['box']
        selection=meta.get('action')=='code_selection'
        if selection and meta.get('context'):
            # Include the expression when practical. Keep the divider visible during resizing.
            cx,cy,cw,ch=meta['context']
            if 0<=cx and cx+cw<=1 and cw<.84:
                x,y,w,h=cx,cy,cw,ch
        if meta.get('content_box') and not selection:
            x,y,w,h=meta['content_box']
        if meta.get('tooltip_box'):
            tx,ty,tw,th=meta['tooltip_box']
            right,bottom=max(x+w,tx+tw),max(y+h,ty+th)
            x,y=min(x,tx),min(y,ty)
            w,h=right-x,bottom-y
        # Leave a safety border for labels and focus rings. Keep the crop even.
        # Keep the workbench intact for full-width rows. A chart mark
        # with a tooltip is a precise target even when tagged as content.
        detail=meta['role']!='content' or bool(meta.get('tooltip'))
        z=8/7 if detail and max(w,h)<.81 else 1
        if selection:
            z=min(1.24,max(1.05,1.32-.32*w-.18*h))
            if meta.get('sidebar_resize') or meta.get('panel_resize'):
                z=1
        def grid(center,extent):
            units=max(1,round(extent/16))
            return round(max(0,min(1,center))*units)/units
        focus=(grid(x+w/2,width),grid(y+h/2,height))
        if meta.get('tooltip'):
            # Keep the chart title in view and leave room for the tooltip.
            focus=(grid(x+w/2,width),grid(min(.12,y),height))
        def fits(point,level,margin=0):
            cut=1-1/level
            return all(a>=p*cut+margin and a+size<=p*cut+1/level-margin
                       for a,size,p in zip((x,y),(w,h),point))
        # A rectangular dead zone with edge clearance prevents re-aiming
        # between neighboring controls and short reading steps.
        if previous:
            prior=getattr(previous,'target',z)
            nearby=abs(previous.focus[0]-focus[0])<.21 and abs(previous.focus[1]-focus[1])<.18
            if nearby and 1<prior<=1.25 and fits(previous.focus,prior,.035):
                focus,z=previous.focus,prior
            elif fits(previous.focus,z,.02) and (nearby or
                    (meta['action']=='scroll' and meta['role']!='code')):
                focus=previous.focus
        if edit.get('instructor') and not meta.get('overview'):
            # Prefer the previous crop while the new target still has ample margin.
            if previous and previous.target>1 and fits(previous.focus,previous.target,.07):
                focus,z=previous.focus,previous.target
            elif detail and not meta.get('page_zoom',1)>1 and fits(focus,1.25,.04):
                z=1.25
        # A visible expression already has the selection for emphasis. Apply
        # this after instructor and previous-shot preferences, only in smart mode.
        pane = meta.get('editor_bounds')
        if selection and pane:
            left, top, right, bottom = pane
            def visible(box):
                bx, by, bw, bh = box
                return left <= bx and top <= by and bx+bw <= right and by+bh <= bottom
            if visible(meta['box']) and visible(meta.get('context') or meta['box']):
                z, delay = 1, 0
        if selection and (meta.get('sidebar_resize') or meta.get('panel_resize')):
            z,delay=1,0
        # Limit combined CSS and camera enlargement for already enlarged pages.
        if meta.get("page_zoom", 1) > 1:
            z=min(z,max(1,1.25/meta["page_zoom"]))
        if not fits(focus,z):
            z=1
        if meta['action']=='scroll':
            delay=meta['event']+.08
        result=dict(edit,camera=z,camera_delay=delay,focus=focus)
        if edit.get('instructor') and meta.get('settled_at') is not None:
            result['camera_delay']=max(0,min(delay,meta['settled_at']-.8*speed))
            result['camera_ramp']=.8*speed
        elif reach and meta['action']!='scroll':
            result['camera_ramp']=max(.58,min(1.12,(reach[-1]/fps+.045)*speed-delay))
        return result
    if not points:
        return dict(edit,camera=1)
    x,y=points[-1][1]
    focus=(round(max(0,min(1,x/width)),4),round(max(0,min(1,y/height)),4))
    if previous and math.dist(previous.focus,focus)<.13:
        focus=previous.focus
    return dict(edit,camera=1.16,camera_delay=delay,focus=focus)


def plan_shots(edits, counts, fps, override=None, *, final=True, previous=1.0, origin=(.5,.4)):
    levels=[float(override if override is not None else e.get('camera',1)) for e in edits]
    if not all(1<=z<=3 for z in levels):
        raise ValueError('Camera zoom must be 1–3')
    shots={}
    for index,(edit,count,target) in enumerate(zip(edits,counts,levels,strict=True),1):
        if edit.get('switch_in') or edit.get('fade_in'):
            previous=1.
        last=count-1
        if last<3:
            continue
        delay=float(edit.get('camera_delay',.2))
        if not math.isfinite(delay) or delay<0:
            raise ValueError('camera_delay must be nonnegative')
        focus=tuple(edit.get('focus',(.5,.4))) if override is None else (.5,.4)
        if len(focus)!=2 or any(not isinstance(v,(int,float)) or not 0<=v<=1 for v in focus):
            raise ValueError('Camera focus requires two fractions between 0 and 1')
        if previous==1:
            origin=focus
        entering=target!=previous or origin!=focus
        exiting=target>1 and ((final and index==len(edits)) or edit.get('switch_out') or edit.get('fade_out'))
        # Reserve reading time and leave the beginning and end of each ramp flat.
        ramp=min(round(1.05*fps),last//(3 if entering and exiting else 2))
        if edit.get('geometry',{}).get('action')=='scroll' and entering:
            available=last-round(delay*fps/float(edit.get('speed',1)))
            ramp=min(ramp,max(1,available//(3 if exiting else 2)))
        rise=ramp if entering else 0
        if rise and edit.get('camera_ramp') and override is None:
            rise=max(1,min(rise,round(edit['camera_ramp']*fps/float(edit.get('speed',1)))))
        fall=ramp if exiting else 0
        if edit.get('smooth') is False:
            rise,fall=min(rise,1),min(fall,1)
        wait=min(round(delay*fps/float(edit.get('speed',1))),max(0,last-rise-fall-ramp//2))
        if previous>1 or target>1:
            shots[index]=Shot(previous,target,wait,rise,fall,last,origin,focus)
        origin=focus
        previous=1. if exiting else target
    return shots


def view(shot,n):
    """Return magnification and stationary point on the source page."""
    if not shot:
        return 1,(.5,.4)
    def ease(t,d):
        return (1-math.cos(math.pi*max(0,min(1,t/d))))/2 if d else 0
    u=ease(n-shot.delay,shot.rise)
    v=ease(n-shot.last+shot.fall,shot.fall)
    return (shot.start+(shot.target-shot.start)*u-(shot.target-1)*v,
            tuple(a+(b-a)*u for a,b in zip(shot.origin,shot.focus)))


def project(box,shot,n):
    z,(a,b)=view(shot,n)
    x,y,w,h=box
    return (a+(x-a)*z,b+(y-b)*z,w*z,h*z)


def editor_camera(shot,edit,size):
    """Return a pane-local camera and even pixel edges for the YUV overlay."""
    from dataclasses import replace
    if not shot or not edit.get('native'):
        return shot,None
    bounds=edit.get('geometry',{}).get('editor_bounds')
    # Older captures do not identify the pane. Keep their workbench intact.
    if not bounds or len(bounds)!=4 or not all(0<=v<=1 for v in bounds):
        return None,None
    w,h=size
    x,y,right,bottom=edges=tuple(2*round(v*d/2) for v,d in zip(bounds,(w,h,w,h)))
    if right-x<16 or bottom-y<16:
        return None,None
    def anchor(point):
        # Retain the gutter and first line when focusing near the start of a file.
        def axis(v):
            return min(1.,max(0.,2*v-.95))
        return axis((point[0]*w-x)/(right-x)),axis((point[1]*h-y)/(bottom-y))
    origin,focus=anchor(shot.origin),anchor(shot.focus)
    if shot.target==1:
        focus=origin
    return replace(shot,origin=origin,focus=focus),edges


def render_camera(shot,w,h,fps,size=None):
    """Use a fixed scaler on holds, subpixel perspective only on ramps."""
    from dataclasses import replace
    ow,oh=size or (w,h)
    scale=f',scale={ow}:{oh}:flags=lanczos+accurate_rnd,setsar=1' if size else ''
    if not shot:
        return scale
    # A fixed crop is equivalent only when its edges are on chroma samples.
    cuts={0,shot.last+1}
    if shot.rise:
        cuts.update([shot.delay,shot.delay+shot.rise])
    if shot.fall:
        cuts.add(shot.last-shot.fall)
    cuts=sorted(cuts)
    segments=[]
    for start,end in zip(cuts,cuts[1:]):
        moving=(shot.rise and start==shot.delay) or (shot.fall and start==shot.last-shot.fall)
        filt=replace(shot,delay=shot.delay-start,last=shot.last-start).filter().replace('--','+')
        if moving:
            filt=scale+filt
        if not moving:
            z,(x,y)=view(shot,start)
            box=(w/z,h/z,w*x*(1-1/z),h*y*(1-1/z))
            if z==1:
                filt=scale
            elif all(abs(a-round(a/2)*2)<.001 for a in box):
                cw,ch,cx,cy=map(round,box)
                filt=f',crop={cw}:{ch}:{cx}:{cy},scale={ow}:{oh}:flags=bicubic,setsar=1'
            else:
                return scale+shot.filter()
        segments.append((start,end,filt))
    if len(segments)==1:
        return segments[0][2]
    count=len(segments)
    graph=f',split={count}'+''.join(f'[s{i}]' for i in range(count))
    for i,(a,b,f) in enumerate(segments):
        graph+=f';[s{i}]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS{f}[t{i}]'
    return graph+';'+''.join(f'[t{i}]' for i in range(count))+f'concat=n={count}:v=1:a=0,settb=1/{fps},setpts=N'
