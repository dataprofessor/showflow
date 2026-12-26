"""Optional centered window layout. Distances are in 1080p design pixels."""
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from math import exp
import re
import hashlib

from PIL import Image, ImageDraw, ImageFilter, ImageOps

POSITIONS = ('overlay','above','below')
BACKGROUNDS = ('tide','aurora','mist','midnight')


def padding(value):
    s = str(value).strip()
    px = float(s[:-1])*10.8 if s.endswith('%') else float(s)
    if not 0 <= px <= 324:
        raise ValueError('Use a padding of 0 to 324 pixels or 0% to 30%')
    return round(px/2)*2


ART={}


def register(data):
    with Image.open(BytesIO(data)) as image:
        image.verify()
    key='image:'+hashlib.sha256(data).hexdigest()
    ART[key]=data
    return key


def background(value):
    if value in ART or re.fullmatch(r'#[0-9a-fA-F]{6},#[0-9a-fA-F]{6}',str(value)):
        return value
    if value not in BACKGROUNDS and not re.fullmatch(r'#[0-9a-fA-F]{6}',str(value)):
        raise ValueError('Choose tide, aurora, mist, midnight or a #RRGGBB color')
    return value


def add_layout_flags(parser):
    parser.add_argument('--browser-padding', type=padding,
                        help='Vertical inset in 1080p pixels or percent of height, e.g. 64 or 6%%')
    parser.add_argument('--background', type=background,
                        help='tide, aurora, mist, midnight or a quoted #RRGGBB color')
    parser.add_argument('--caption-position', choices=POSITIONS,
                        help='Place captions on the page or in the space above or below it')


@dataclass(frozen=True)
class Layout:
    browser_padding: int
    background: str
    caption_position: str

    @classmethod
    def from_plan(cls, plan):
        position=plan.get('caption_position','overlay')
        if position not in POSITIONS:
            raise ValueError('Unknown caption position')
        pad=padding(plan.get('browser_padding',0))
        if position!='overlay':
            pad=max(60,pad or 64)
        color=plan.get('background','aurora')
        if plan.get('background_image'):
            with Image.open(plan['background_image']) as original:
                image=ImageOps.exif_transpose(original).convert('RGB')
                image.thumbnail((3840,2160))
                color=register(encode_png(image))
            pad=pad or 64
        return cls(pad,background(color),position)

    def geometry(self, scale):
        y=self.browser_padding*scale
        x=round(y*16/9/2)*2
        return x,y,1920*scale-2*x,1080*scale-2*y

    def place(self,cmd,filters,work,scale,scaled=False,desktop=None,paired=False):
        if not self.browser_padding:
            return filters
        x,y,w,h=self.geometry(scale)
        data,_=matte(self.background,self.browser_padding,scale,desktop,paired)
        (work/'window.png').write_bytes(data)
        stream=cmd.count('-i')
        cmd.extend(['-i','window.png'])
        resize='' if scaled else f',scale={w}:{h}:flags=lanczos,setsar=1'
        return (filters+resize+','
                f'pad={1920*scale}:{1080*scale}:{x}:{y}[window];'
                f'[window][{stream}:v]overlay=0:0')

    def caption_samples(self,samples,scale):
        if self.caption_position=='overlay':
            return samples
        _,edges=matte(self.background,self.browser_padding,scale)
        return [edges[self.caption_position]]


def encode_png(image):
    data=BytesIO()
    image.save(data,'PNG',compress_level=1)
    return data.getvalue()


@lru_cache(maxsize=2)
def matte(color,pad,k,desktop=None,paired=False):
    """Render the static background once, with a transparent window cutout."""
    x,y,w,h=Layout(pad,color,'overlay').geometry(k)
    size=(1920*k,1080*k)
    canvas=wallpaper(color,size)
    if desktop and pad>=36:
        if __package__:
            from .macdesk import menu
        else:
            from macdesk import menu
        bar=menu(desktop[0],k,desktop[1])
        canvas.paste(bar,(0,0),bar)
    if paired:
        # The individual windows own their contours. A shadow around the
        # whole capture area would reveal an empty frame during a drag.
        canvas.putalpha(255)
        ImageDraw.Draw(canvas).rounded_rectangle((x,y,x+w-1,y+h-1),16*k,fill=(0,0,0,0))
        return encode_png(canvas), {}
    return frame_matte(canvas,size,x,y,w,h,k)


def wallpaper(color,size):
    if color=='tide':
        color='#3A8EEE,#8539DE'
    if color in ART:
        with Image.open(BytesIO(ART[color])) as original:
            canvas=ImageOps.fit(original.convert('RGB'),size,Image.Resampling.LANCZOS)
    elif ',' in color:
        a,b=color.split(',')
        canvas=ImageOps.colorize(Image.linear_gradient('L'),a,b).resize(size)
    elif color.startswith('#'):
        canvas=Image.new('RGB',size,color)
    else:
        base,spots={
            'aurora':((25,28,66),[(0,.9,(35,146,169)),(.55,-.2,(107,94,215)),(1,.88,(167,89,160))]),
            'mist':((211,221,241),[(0,.2,(166,220,221)),(.62,1,(247,226,203)),(1,.1,(191,182,238))]),
            'midnight':((14,18,27),[(0,.2,(40,55,78)),(.85,.98,(39,49,71))])
        }[color]
        canvas=Image.new('RGB',(160,90))
        for i in range(160):
            for j in range(90):
                rgb=base
                for a,b,tone in spots:
                    mix=exp(-4*((i/159-a)**2+(j/89-b)**2))
                    rgb=tuple(round(c+(target-c)*mix) for c,target in zip(rgb,tone))
                canvas.putpixel((i,j),rgb)
        canvas=canvas.resize(size,Image.Resampling.BICUBIC)
    return canvas


def window_shadow(canvas,box,radius,k=1):
    size=canvas.size
    mask=Image.new('L',size)
    ImageDraw.Draw(mask).rounded_rectangle(box,radius,fill=255)
    shadow=Image.new('L',size)
    shadow.paste(mask,(0,9*k))
    shadow=shadow.filter(ImageFilter.GaussianBlur(18*k)).point(lambda v:v*.36)
    canvas.paste('black',(0,0,*size),shadow)
    return mask


def frame_matte(canvas,size,x,y,w,h,k):
    mask=window_shadow(canvas,(x,y,x+w-1,y+h-1),16*k,k)
    edges={name:encode_png(canvas.crop((0,t,size[0],t+y)).resize((160,24)))
           for name,t in [('above',0),('below',size[1]-y)]}
    canvas.putalpha(ImageOps.invert(mask))
    return encode_png(canvas),edges
