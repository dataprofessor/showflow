"""Two-window Mission Control animation between captured desktop scenes."""
from io import BytesIO
from pathlib import Path
import subprocess
if __package__:
    from .credentials import child_env
else:
    from credentials import child_env

from PIL import Image, ImageDraw, ImageFont, ImageFilter

if __package__:
    from .camera import view
    from .layout import wallpaper
    from .polish import resize_icons
else:
    from camera import view
    from layout import wallpaper
    from polish import resize_icons

modes=('mission-control','fade','cut')


def window(step):
    name=step.get('surface')
    return 'editor' if name in ('editor','terminal') else name


def configure(edit,steps,index,mode,key=window):
    if mode not in modes:
        raise ValueError('Invalid app transition')
    edit['app_transition']=mode
    for side,j in [('in',index-1),('out',index+1)]:
        change=0<=j<len(steps) and key(steps[j])!=key(steps[index])
        edit['fade_'+side]=change and mode=='fade'
        edit['switch_'+side]=change and mode=='mission-control'


def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)


def mix(a,b,t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))


def endpoint(data,scale):
    jpeg,bar,pos,shot,n=data
    page=Image.open(BytesIO(jpeg)).convert('RGB')
    # Match the scene encoder's limited-range YUV page before compositing
    # the full-range toolbar and wallpaper. Keep dark themes steady at cuts.
    page=page.point(lambda channel:(channel-16)*255/219)
    w,h=1920*scale,1080*scale
    top=h-page.height if bar else 0
    z,(a,b)=view(shot,n)
    x,y=(1-1/z)*a,(1-1/z)*b
    if pos:
        pos=(round((pos[0]/page.width-x)*z*w),round((pos[1]/page.height-y)*z*(h-top)+top))
    if z!=1:
        page=page.crop((x*page.width,y*page.height,(x+1/z)*page.width,(y+1/z)*page.height))
    frame=Image.new('RGB',(w,h))
    frame.paste(page.resize((w,h-top)),(0,top))
    if top>0:
        frame.paste(Image.open(BytesIO(bar)).resize((w,top)))
    return frame,pos


def controls(k):
    # Small translucent Spaces strip and a compact dock for the demo desktop.
    w=1920*k
    strip=Image.new('RGBA',(w,72*k),(16,20,39,105))
    d=ImageDraw.Draw(strip)
    font=ImageFont.truetype(str(Path(__file__).with_name('fonts')/'UbuntuSans.ttf'),18*k)
    d.rounded_rectangle((963*k,20*k,1065*k,52*k),6*k,(255,255,255,60))
    d.text((905*k,36*k),'Desktop 1',font=font,fill='#DEDFEB',anchor='mm')
    d.text((1014*k,36*k),'Desktop 2',font=font,fill='white',anchor='mm')
    d.text((1884*k,36*k),'+',font=ImageFont.truetype(font.path,34*k),anchor='mm')
    return strip,dock_layer(k)


def dock_layer(k):
    """Draw generic app tiles without using a screenshot atlas."""
    icons = [('F','#138BDC'), ('@','#1D69CF'), ('W','#138877'), ('>_','#25262C'),
             ('N','#DC9619'), ('=','#595DC4'), ('+','#139BCA'), ('<>','#1765B6')]
    s=4
    width=2*16+44+(len(icons)-1)*59
    layer=Image.new('RGBA',(width*s,78*s))
    d=ImageDraw.Draw(layer)
    d.rounded_rectangle((0,0,layer.width-1,layer.height-1),25*s,
                        (202,205,213,112),(255,255,255,108),3)
    size=44*s
    mask=Image.new('L',(size,size))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,size-1,size-1),11*s,255)
    shadow=Image.new('RGBA',layer.size)
    sprites=Image.new('RGBA',layer.size)
    font = ImageFont.truetype(str(Path(__file__).with_name('fonts')/'UbuntuSans.ttf'), 23*s)
    for j,(symbol,color) in enumerate(icons):
        x,y=(16+j*59)*s,17*s
        icon=Image.new('RGBA',(size,size),color)
        ImageDraw.Draw(icon).text((size/2,size/2),symbol,'white',font=font,anchor='mm')
        icon.putalpha(mask)
        shadow.paste((0,0,0,79),(x,y+s,x+size,y+s+size),mask)
        sprites.alpha_composite(icon,(x,y))
        if j in (0,2,7):
            d.ellipse((x+19.5*s,68*s,x+24.5*s,73*s),'white')
    layer.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(1.6*s)))
    layer.alpha_composite(sprites)
    return layer.resize((width*k,78*k),Image.Resampling.LANCZOS)


def place_dock(canvas,dock,k,u):
    if u<=0:
        return
    x=(canvas.width-dock.width)//2
    y=canvas.height-round(85*k*u)
    # Extend the blur sample above the shelf, clipping to the desktop edge.
    margin=20*k
    region=canvas.crop((x-margin,y-margin,x+dock.width+margin,canvas.height))
    glass=region.filter(ImageFilter.GaussianBlur(10*k)).crop(
        (margin,margin,margin+dock.width,margin+dock.height))
    matte=Image.new('L',dock.size)
    ImageDraw.Draw(matte).rounded_rectangle((0,0,dock.width-1,dock.height-1),25*k,255)
    canvas.paste(glass,(x,y),matte)
    canvas.paste(dock,(x,y),dock)


def put(canvas,source,rect,k,highlight,shadow_strength=1):
    x,y,w,h=rect
    r=round(16*w/1920)
    # Blur a quarter-size mask to keep the per-frame cost small at UHD.
    p=48*k
    shadow=Image.new('L',((w+2*p)//4,(h+2*p)//4))
    ImageDraw.Draw(shadow).rounded_rectangle((p//4,p//4,(p+w)//4,(p+h)//4),r//4,round(92*shadow_strength))
    shadow=shadow.filter(ImageFilter.GaussianBlur(4.5*k)).resize((w+2*p,h+2*p))
    canvas.paste('black',(x-p,y-p+9*k,x+w+p,y+h+p+9*k),shadow)
    mask=Image.new('L',(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),r,255)
    canvas.paste(source.resize((w,h),Image.Resampling.BILINEAR),(x,y),mask)
    if highlight:
        ImageDraw.Draw(canvas,'RGBA').rounded_rectangle((x-3*k,y-3*k,x+w+3*k,y+h+3*k),r+3*k,
            outline=(70,162,255,round(255*highlight)),width=3*k)


def motion(t):
    """Normalized window spread, control reveal and hover intensity."""
    # The selected window comes forward before the return motion starts.
    spread=ease(t/.34)-ease((t-1.09)/.31)
    controls=ease((t-.035)/.32)-ease((t-1.12)/.27)
    hover=ease((t-.63)/.105)-ease((t-1.01)/.08)
    return spread,controls,hover


def overview(k,end):
    # Place the selected window under the pointer when possible. The two
    # diagonals correspond to the two layouts in the reference recording.
    right=end[0]>960*k
    low=end[1]>540*k
    def rect(r,l):
        return ((970 if r else 20)*k,(459 if l else 116)*k,930*k,round(930*k*9/16))
    return rect(right,low),rect(not right,not low)


def pointer(t,start,end,rect,k):
    # Keep the selection inside the window, away from the edges. Only move
    # during expansion if the next recorded point lies outside the thumbnail.
    x,y,w,h=rect
    aim=(max(x+50*k,min(end[0],x+w-50*k)),max(y+42*k,min(end[1],y+h-42*k)))
    u=ease((t-.35)/.40)
    px,py=mix(start,aim,u)
    bend=min(32*k,((start[0]-aim[0])**2+(start[1]-aim[1])**2)**.5*.09)
    return mix((px,py-round(4*bend*u*(1-u))),end,ease((t-1.09)/.31))


def tooltip(canvas,rect,title,k,opacity):
    if opacity<=0 or not title:
        return
    font=ImageFont.truetype(str(Path(__file__).with_name('fonts')/'UbuntuSans.ttf'),17*k)
    width=round(font.getlength(title))+28*k
    height=34*k
    label=Image.new('RGBA',(width,height))
    d=ImageDraw.Draw(label)
    d.rounded_rectangle((0,0,width-1,height-1),8*k,(33,33,37,round(226*opacity)),
                        (255,255,255,round(90*opacity)),k)
    d.text((width//2,height//2),title,font=font,anchor='mm',fill=(255,255,255,round(255*opacity)))
    x,y,w,h=rect
    canvas.paste(label,(x+(w-width)//2,y+(h-height)//2),label)


def animate(cap,i,path):
    k,fps=cap.scale,cap.fps
    old,start=endpoint(cap.endpoints[i-1,'out'],k)
    new,end=endpoint(cap.endpoints[i,'in'],k)
    full=cap.layout.geometry(k)
    bg=wallpaper(cap.layout.background,old.size)
    strip,dock=controls(k)
    if __package__:
        from .macdesk import menu
    else:
        from macdesk import menu
    menus=[menu(e['desktop'][0],k,e['desktop'][1]) if e.get('desktop') and cap.layout.browser_padding>=36 else None
           for e in (cap.edits[i-1],cap.edits[i])]
    arrow=resize_icons(cap.icons,cap.style['cursor_size']).get('arrow')
    sprite=Image.frombytes('RGBA',(144,144),arrow) if arrow else None
    def screen(p):
        return (full[0]+round(p[0]*full[2]/old.width),full[1]+round(p[1]*full[3]/old.height))
    end=screen(end) if end else (650*k,410*k)
    start=screen(start) if start else end
    chosen,other=overview(k,end)
    title=cap.edits[i].get('window_title') or ('Visual Studio Code' if window(cap.edits[i])=='editor' else 'Browser')
    count=round(1.4*fps)
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{old.width}x{old.height}',
         '-r',str(fps),'-i','-']
    if cap.draft:
        cmd+=['-vf','scale=1280:720:flags=bilinear']
    cmd+=[*cap.args,'-video_track_timescale',str(fps*1000),str(path)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,env=child_env()) as proc:
        last=None
        for n in range(count):
            t=n/fps
            u,reveal,focus=motion(t)
            selected=t>=1.09
            state=(u,reveal,focus,selected)
            if state!=last:
                canvas=bg.copy()
                a=(old,mix(full,other,u),0)
                b=(new,mix(full,chosen,u),focus)
                back,front=(a,b) if selected else (b,a)
                if u>0:
                    put(canvas,*back[:2],k,back[2],shadow_strength=ease(u/.35))
                put(canvas,*front[:2],k,front[2])
                if focus:
                    tooltip(canvas,chosen,title,k,focus)
                bar=menus[selected]
                if bar and reveal<1:
                    canvas.paste(bar,(0,-round(bar.height*reveal)),bar)
                canvas.paste(strip,(0,round((reveal-1)*strip.height)),strip)
                place_dock(canvas,dock,k,reveal)
                last=state
            frame=canvas.copy()
            if sprite:
                pos=pointer(t,start,end,chosen,k)
                frame.paste(sprite,(pos[0]-60,pos[1]-60),sprite)
            proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise RuntimeError('Mission Control encoding failed')
    return count


def insert(cap,parts):
    output=[]
    for i,part in enumerate(parts,1):
        if (i,'in') in cap.endpoints and (i-1,'out') in cap.endpoints:
            path=cap.root/f'switch{i}.mp4'
            cap.switches[i]=animate(cap,i,path)
            output.append(path)
        output.append(part)
    if cap.switches:
        tick=shift=0
        trace=[]
        for i in range(1,len(parts)+1):
            shift+=cap.switches.get(i,0)
            end=tick+cap.lengths[i]
            trace.extend((n+shift,*p) for n,*p in cap.trace if tick<=n<end)
            tick=end
        cap.trace=trace
    return output
