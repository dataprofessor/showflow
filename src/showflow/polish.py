"""Optional presentation layers. All user text is rasterized outside FFmpeg."""
from pathlib import Path
import argparse
from PIL import Image,ImageDraw,ImageFilter,ImageFont

OPTIONS=('clicks','spotlight','shortcuts','watermark','intro','outro','cursor_size')
CARD_SECONDS=2


def flags(p):
    for key in OPTIONS[:3]:
        p.add_argument('--'+key,action=argparse.BooleanOptionalAction,default=None)
    p.add_argument('--watermark',nargs='?',const='Data Professor')
    p.add_argument('--intro',metavar='TITLE')
    p.add_argument('--outro',metavar='TITLE')
    p.add_argument('--cursor-size',type=float)
    p.add_argument('--qa',action=argparse.BooleanOptionalAction,default=None,help='Save a timestamped review report')
    p.add_argument('--background-image')


def style(plan):
    result={key:plan.get(key) for key in OPTIONS}
    size=float(plan.get('cursor_size') or 1)
    if not .5<=size<=1.5 or plan.get('cursor_size')==0:
        raise ValueError('Cursor size must be between 0.5 and 1.5')
    result['cursor_size']=size
    return result


def resize_icons(icons,factor):
    if factor==1:
        return icons
    result={}
    for key,data in icons.items():
        sprite=Image.frombytes('RGBA',(144,144),data)
        new=Image.new('RGBA',sprite.size)
        offset=60-round(60*factor)
        new.paste(sprite.resize((round(144*factor),)*2,Image.Resampling.LANCZOS),(offset,offset))
        result[key]=new.tobytes()
    return result


def layer(cmd,graph,root,png,x,y,fps,start=None,duration=None):
    idx=cmd.count('-i')
    name=f'layer{idx}.png'
    png.save(root/name,compress_level=1)
    if duration is None:
        cmd.extend(['-i',name])
        return graph+f'[base{idx}];[base{idx}][{idx}:v]overlay={x}:{y}'
    fade=min(.12,duration/3)
    cmd.extend(['-framerate',str(fps),'-loop','1','-t',str(duration),'-i',name])
    return (graph+f'[base{idx}];[{idx}:v]format=rgba,fade=in:d={fade}:alpha=1,'
            f'fade=out:st={duration-fade}:d={fade}:alpha=1,setpts=PTS+{start}/TB[layer{idx}];'
            f'[base{idx}][layer{idx}]overlay={x}:{y}:eof_action=pass')


def label(text,k):
    font=ImageFont.truetype(Path(__file__).with_name('fonts')/'DejaVuSans-Bold.ttf',22*k)
    if font.getlength(text)>1500*k:
        raise ValueError('Shorten watermark or shortcut')
    im=Image.new('RGBA',(int(font.getlength(text))+38*k,48*k))
    draw=ImageDraw.Draw(im)
    draw.rounded_rectangle((0,0,im.width-1,im.height-1),9*k,fill=(12,20,34,198))
    draw.text((im.width//2,23*k),text,font=font,anchor='mm',fill='white')
    return im


def active(style,meta):
    return bool(meta and (style['spotlight'] or (style['clicks'] and 'click' in meta['action'])
                          or (style['shortcuts'] and meta.get('shortcut'))))


def interaction(cap,cmd,graph,work,index,offset=0):
    edit=cap.edits.get(index,{})
    meta=edit.get('geometry')
    s=cap.style
    if not active(s,meta):
        return graph
    k,fps=cap.scale,cap.fps
    w,h=cap.viewport['width'],1080*k if edit.get('native') else cap.viewport['height']
    event=meta['event']/float(edit.get('speed',1))
    end=offset+cap.lengths[index]/fps
    when=offset+event
    if s['spotlight']:
        start=max(offset,when-(0 if meta['action']=='scroll' else .42))
        duration=min(end,when+(.14 if meta.get('navigation') else .85))-start
        if duration>.08:
            x,y,a,b=meta['box']
            mask=Image.new('L',(w,h),100)
            ImageDraw.Draw(mask).rounded_rectangle((x*w-14*k,y*h-14*k,(x+a)*w+14*k,(y+b)*h+14*k),16*k,fill=0)
            im=Image.new('RGBA',(w,h))
            im.putalpha(mask.filter(ImageFilter.GaussianBlur(7*k)))
            graph=layer(cmd,graph,work,im,0,0,fps,start,duration)
    if s['clicks'] and 'click' in meta['action']:
        x,y=meta['pointer']
        im=Image.new('RGBA',(64*k,64*k))
        draw=ImageDraw.Draw(im)
        draw.ellipse((8*k,8*k,56*k,56*k),fill=(58,142,238,40),outline='#3A8EEE',width=3*k)
        graph=layer(cmd,graph,work,im,int(w*x)-32*k,int(h*y)-32*k,fps,max(offset,when-.09),.31)
    if s['shortcuts'] and meta.get('shortcut'):
        text=meta['shortcut'].replace('Meta+','⌘ ').replace('Shift+','⇧ ').replace('+',' + ')
        graph=layer(cmd,graph,work,label(text,k),40*k,104*k,fps,max(offset,when-.1),min(1.2,end-when+.1))
    return graph


def titles(cap,cmd,graph,work,first,last):
    k,fps=cap.scale,cap.fps
    s=cap.style
    w,h=1920*k,1080*k
    if s['watermark']:
        graph=layer(cmd,graph,work,label(s['watermark'],k),'W-w-'+str(22*k),10*k,fps)
    added=0
    for title,opening in [(s['intro'] if first else None,True),(s['outro'] if last else None,False)]:
        if not title:
            continue
        im=Image.new('RGB',(w,h),'#0D172C')
        draw=ImageDraw.Draw(im)
        draw.rounded_rectangle((w//2-65*k,h//2-90*k,w//2+65*k,h//2-81*k),4*k,fill=cap.badge_color)
        font=ImageFont.truetype(Path(__file__).with_name('fonts')/'DejaVuSans-Bold.ttf',64*k)
        if font.getlength(title)>w*.9 or '\n' in title:
            raise ValueError('Please shorten the title card')
        draw.text((w//2,h//2),title,anchor='mm',font=font,fill='white')
        idx=cmd.count('-i')
        name=f'card{idx}.png'
        im.save(work/name)
        cmd.extend(['-framerate',str(fps),'-loop','1','-t',str(CARD_SECONDS),'-i',name])
        args=f'[title{idx}][main{idx}]' if opening else f'[main{idx}][title{idx}]'
        graph+=(f'[main{idx}];[{idx}:v]format=yuv420p,setsar=1[title{idx}];'
                f'{args}concat=n=2:v=1:a=0,settb=1/{fps},setpts=N')
        added+=CARD_SECONDS*fps
    return graph,added
