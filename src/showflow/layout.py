"""Optional centered window layout. Distances are in 1080p design pixels."""
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from math import exp
import json
from pathlib import Path
import re
import hashlib

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

POSITIONS = ('overlay','above','below')
SPECTRUM = json.loads(Path(__file__).with_name("spectrum.json").read_text(encoding="utf-8"))
BACKGROUNDS = ('tide','aurora','mist','midnight', *SPECTRUM["light"])


def resolve_background(name, theme=None):
    """Resolve a Spectrum name independently of application appearance."""
    if theme is not None and theme not in ("light", "dark"):
        raise ValueError("Choose light or dark for background_theme")
    if name in SPECTRUM["light"]:
        return SPECTRUM[theme or "dark"][name]
    if theme is not None:
        raise ValueError("background_theme requires a Spectrum name such as sapphire")
    return background(name)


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
        raise ValueError('Choose a Spectrum name, tide, aurora, mist, midnight or one or two #RRGGBB colors')
    return value


def add_layout_flags(parser):
    parser.add_argument('--browser-padding', type=padding,
                        help='Vertical inset in 1080p pixels or percent of height, e.g. 64 or 6%%')
    parser.add_argument('--background', type=background,
                        help='Spectrum name, tide, aurora, mist, midnight, or one or two hex colors')
    parser.add_argument('--background-theme', choices=('light','dark'),
                        help='Spectrum shade, independent of --theme (default dark)')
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
        shade = plan.get("background_theme")
        if color in SPECTRUM["light"] and "browser_padding" not in plan:
            pad = pad or 54
        if plan.get('background_image'):
            if shade is not None or color in SPECTRUM["light"]:
                raise ValueError("Choose a background image or a Spectrum gradient")
            with Image.open(plan['background_image']) as original:
                image=ImageOps.exif_transpose(original).convert('RGB')
                image.thumbnail((3840,2160))
                color=register(encode_png(image))
            pad=pad or 64
        return cls(pad,resolve_background(color,shade),position)

    def geometry(self, scale):
        y=self.browser_padding*scale
        x=round(y*16/9/2)*2
        return x,y,1920*scale-2*x,1080*scale-2*y

    def place(self,cmd,filters,work,scale,scaled=False,desktop=None,paired=False,track=None):
        if not self.browser_padding:
            return filters
        x,y,w,h=self.geometry(scale)
        stream=cmd.count('-i')
        overlay=f'[{stream}:v]'
        timing=''
        if track:
            stamps,boxes,fps,clock,source_scale=track
            background=wallpaper(self.background,(1920*scale,1080*scale))
            with (work/'windows.png').open('wb') as output:
                for bounds in boxes:
                    layer=window_layer(background,(x,y,w,h),bounds,scale,source_scale)
                    output.write(encode_png(layer))
            cmd.extend(['-f','image2pipe','-framerate',str(fps),'-vcodec','png','-i','windows.png'])
            timing=f"{overlay}setpts='{clock(stamps)}'[contours];"
            overlay='[contours]'
        else:
            data,_=matte(self.background,self.browser_padding,scale,desktop,paired)
            (work/'window.png').write_bytes(data)
            cmd.extend(['-i','window.png'])
        resize='' if scaled else f',scale={w}:{h}:flags=lanczos,setsar=1'
        return (filters+resize+','
                f'pad={1920*scale}:{1080*scale}:{x}:{y}[window];'
                f'{timing}[window]{overlay}overlay=0:0')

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
    if color in SPECTRUM["light"]:
        color = resolve_background(color)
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


def paired_wallpaper(layout, scale):
    size = (1920*scale, 1080*scale)
    x, y, w, h = layout.geometry(scale)
    return wallpaper(layout.background, size).crop((x, y, x+w, y+h)).resize(size)


def replace_wallpaper(data, canvas, bounds, scale):
    """Change only the exposed desktop outside recorded window rectangles."""
    if not 1 <= len(bounds) <= 3:
        raise ValueError("Invalid paired window count")
    mask = Image.new("L", canvas.size)
    draw = ImageDraw.Draw(mask)
    for rect in bounds:
        if len(rect) != 4 or any(type(v) is not int or abs(v) > 8192 for v in rect):
            raise ValueError("Invalid paired window bounds")
        draw.rounded_rectangle(rect, radius=16*scale, fill=255)
    with Image.open(BytesIO(data)) as original:
        if original.size != canvas.size:
            raise ValueError("Paired window frame dimensions changed")
        result = Image.composite(original, canvas, mask)
    buf = BytesIO()
    result.save(buf, "JPEG", quality=95, subsampling=0)
    return buf.getvalue()


@lru_cache(maxsize=12)
def _corner(radius):
    """Supersample only the corner tile, leaving straight edges pixel-aligned."""
    r=radius*8
    tile=Image.new("L",(r,r))
    ImageDraw.Draw(tile).ellipse((0,0,2*r-1,2*r-1),fill=255)
    return tile.resize((radius,radius),Image.Resampling.BOX)


def rounded_mask(size,box,radius):
    left,top,right,bottom=box
    r=min(radius,(right-left+1)//2,(bottom-top+1)//2)
    mask=Image.new("L",size)
    ImageDraw.Draw(mask).rectangle(box,fill=255)
    if r>0:
        corner=_corner(r)
        mask.paste(corner,(left,top))
        mask.paste(ImageOps.mirror(corner),(right-r+1,top))
        mask.paste(ImageOps.flip(corner),(left,bottom-r+1))
        mask.paste(corner.transpose(Image.Transpose.ROTATE_180),(right-r+1,bottom-r+1))
    return mask


def _shadow(mask,k):
    # A soft ambient shadow plus a tighter contact shadow below the sill.
    size=mask.size
    small=mask.resize((size[0]//(2*k),size[1]//(2*k)),Image.Resampling.BOX)
    alpha=Image.new('L',small.size)
    for offset,blur,opacity in ((6,11,.36),(1,2.2,.22)):
        layer=Image.new('L',small.size)
        layer.paste(small,(0,offset))
        layer=layer.filter(ImageFilter.GaussianBlur(blur)).point(lambda v:v*opacity)
        alpha=ImageChops.screen(alpha,layer)
    return alpha.resize(size,Image.Resampling.BILINEAR)


def window_shadow(canvas,box,radius,k=1):
    mask=rounded_mask(canvas.size,box,radius)
    canvas.paste('black',(0,0,*canvas.size),_shadow(mask,k))
    return mask


def window_layer(background,area,bounds,k,source_scale):
    """Punch out windows in paint order. Keep each shadow over lower windows."""
    x,y,w,h=area
    if not bounds or len(bounds)>3:
        raise ValueError("Invalid paired window count")
    canvas=background.convert("RGBA")
    for box in bounds:
        if len(box)!=4 or any(type(v) is not int or abs(v)>8192 for v in box):
            raise ValueError("Invalid paired window bounds")
        a,b,c,d=box
        left=x+max(0,round(a*w/(1920*source_scale)))
        top=y+max(0,round(b*h/(1080*source_scale)))
        right=x+min(w,round((c+1)*w/(1920*source_scale)))
        bottom=y+min(h,round((d+1)*h/(1080*source_scale)))
        if right<=left or bottom<=top:
            continue
        mask=rounded_mask(canvas.size,(left,top,right-1,bottom-1),17*k)
        layer=Image.new("RGBA",canvas.size)
        layer.putalpha(_shadow(mask,k))
        canvas.alpha_composite(layer)
        canvas.putalpha(ImageChops.subtract(canvas.getchannel("A"),mask))
    return canvas


def frame_matte(canvas,size,x,y,w,h,k):
    mask=window_shadow(canvas,(x,y,x+w-1,y+h-1),17*k,k)
    edges={name:encode_png(canvas.crop((0,t,size[0],t+y)).resize((160,24)))
           for name,t in [('above',0),('below',size[1]-y)]}
    canvas.putalpha(ImageOps.invert(mask))
    return encode_png(canvas),edges
