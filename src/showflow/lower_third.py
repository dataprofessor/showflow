"""Instructional captions. Measure the sequence once in a common 1080p coordinate system."""
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from math import ceil
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageColor

if __package__:
    from .caption_content import parts
    from .captions import FONTS, CODE_FONT, caption_runs, font_name, transparency
else:
    from caption_content import parts
    from captions import FONTS, CODE_FONT, caption_runs, font_name, transparency


@dataclass(frozen=True)
class Design:
    text_align: str = 'left'
    background: str = '#091D24'
    accent: str = '#92F5DD'
    heading_color: str | None = None
    text_color: str | None = None
    progress: str = 'segments'
    show_step: bool = True
    padding: int = 28
    radius: int = 20
    shadow: float = .32
    width: str | float = 'auto'
    rise: bool = False
    gradient: bool = False

    def __post_init__(self):
        for color in (self.background, self.accent,
                      self.heading_color if self.heading_color is not None else '#FFFFFF',
                      self.text_color if self.text_color is not None else '#FFFFFF'):
            if not isinstance(color, str) or not re.fullmatch('#[0-9a-fA-F]{6}', color):
                raise ValueError('Use #RRGGBB caption colors')
        if self.text_align not in ('left','center','right') or self.progress not in ('segments','bar','none'):
            raise ValueError('Choose left/center/right alignment and segments/bar/none progress')
        if type(self.gradient) != bool or type(self.show_step) != bool or type(self.rise) != bool:
            raise ValueError('Use booleans for show_step and rise')
        if type(self.padding) != int or not 8 <= self.padding <= 80 or type(self.radius) != int or not 0 <= self.radius <= 100:
            raise ValueError('Use padding 8–80 and radius 0–100')
        if not isinstance(self.shadow, (float,int)) or not 0 <= self.shadow <= 1:
            raise ValueError('Use shadow intensity 0–1')
        self.pixels()

    def pixels(self):
        if self.width == 'auto':
            return None
        w = self.width
        if isinstance(w, str) and w.endswith('%'):
            w = transparency(w)
        if type(w) not in (float,int) or not 0 < w <= 1920 or 1 < w < 150:
            raise ValueError('Use auto, a proportion or a width in 1080p pixels')
        return min(1824, max(1, round(w*1920 if w <= 1 else w)))


@lru_cache(maxsize=48)
def face(name, size, bold):
    path = CODE_FONT if name == 'code' else FONTS[font_name(name)]
    if bold and name == 'dejavu':
        path = FONTS['bold']
    font = ImageFont.truetype(path, size)
    if bold and name in ('inter','ubuntu'):
        axes = font.get_variation_axes()
        font.set_variation_by_axes([700 if a['name'] == b'Weight' else a['default'] for a in axes])
    return font


def lines(value, name, limit):
    """Wrap runs at spaces and split oversized tokens without discarding inline code."""
    result = []
    for heading, text in zip((True,False), parts(value)):
        if len(text)>4096:
            raise ValueError('Shorten the lower third')
        if not text.strip():
            continue
        line = []
        space = ''
        for run, code in caption_runs(text):
            font = face('code' if code else name, (40 if heading else 30)*2, heading)
            for word in re.findall(r'\s+|\S+',run):
                if word.isspace():
                    space = ' '
                    continue
                prefix = space if line else ''
                space = ''
                if line and sum(f.getlength(s) for s,f in line)+font.getlength(prefix+word)>limit*2:
                    result.append(line)
                    line, prefix = [], ''
                while font.getlength(word)>limit*2:
                    lo, hi = 1, len(word)
                    while hi-lo>1:
                        mid=(lo+hi)//2
                        if font.getlength(word[:mid])<=limit*2:
                            lo=mid
                        else:
                            hi=mid
                    result.append([(word[:lo],font)])
                    word=word[lo:]
                line.append((prefix+word,font))
        if line:
            result.append(line)
    return result


def measure(value, name, limit):
    rows = []
    y = width = 0
    for line in lines(value, name, limit):
        bounds = [f.getbbox(s,anchor='ls') for s,f in line]
        top = min(b[1] for b in bounds)
        bottom = max(b[3] for b in bounds)
        length = sum(f.getlength(s) for s,f in line)
        if rows:
            y += 28 if rows[-1][0][0][1].size != line[0][1].size else 18
        rows.append((line,y-top,length))
        width = max(width,length)
        y += bottom-top
    return rows, ceil(width/2), y


def even(n):
    return 2*ceil(n/2)


def png(image, scale):
    if scale == 1:
        image = image.resize((image.width//2,image.height//2),Image.Resampling.LANCZOS)
    data = BytesIO()
    image.save(data, 'PNG', compress_level=2)
    return data.getvalue()


@dataclass(frozen=True)
class Layers:
    panel: bytes
    mask: bytes
    text: bytes
    progress: bytes
    rise: bool
    enter: bool
    leave: bool


class Sequence:
    def __init__(self, design, steps, font, override=False):
        self.design = d = design
        self.diagnostics = {}
        self.active = [bool(e.get('caption')) for e in steps]
        self.rail = 0
        if d.show_step or d.progress != 'none':
            self.rail = max(100, 36*len(str(len(steps)))) + 2*d.padding
        inset = 2*d.padding + self.rail
        limit = (d.pixels() or 1520) - inset
        if limit < 150:
            raise ValueError('Caption width leaves too little room for text')
        widest = tallest = 0
        for e in steps:
            if e.get('caption'):
                name = font if override else e.get('caption_font',font)
                _, w, h = measure(e['caption'],name,limit)
                widest, tallest = max(widest,w), max(tallest,h)
        self.width = even(d.pixels() or min(1520, max(960, widest+inset+12)))
        self.height = even(max(80,tallest/2)+2*d.padding)
        if self.height > 500:
            raise ValueError('Shorten the lower third or increase its width')
        self.limit = self.width-inset

    def render(self, index, total, value, scale, name, level, alpha, text_alpha):
        d = self.design
        # Oversample the card and shadow together. Keep the outer halo off the ink.
        s = 40
        w,h = self.width*2,self.height*2
        size = (w+2*s,h+2*s)
        rect = (s,s,s+w-1,s+h-1)
        radius = min(d.radius*2,h//2)
        bg = ImageColor.getrgb(d.background)
        light = level*(1-alpha)+alpha*sum(c*t for c,t in zip(bg,(.299,.587,.114))) >= 140
        ink = '#0B1F26' if light else '#FFFFFF'
        body = '#213A44' if light else '#DFEBEF'
        accent = '#006253' if light and d.accent == '#92F5DD' else d.accent
        mask = Image.new('L',size)
        if d.shadow and alpha:
            ImageDraw.Draw(mask).rounded_rectangle((s,s+10,s+w-1,s+h+9),radius,round(255*d.shadow*alpha))
            mask = mask.filter(ImageFilter.GaussianBlur(14))
        ImageDraw.Draw(mask).rounded_rectangle(rect,radius,255)
        panel = Image.new('RGBA',size,'black')
        base = ImageDraw.Draw(panel)
        base.rounded_rectangle(rect,radius,(*bg,round(alpha*255)))
        if d.gradient:
            for row in range(h):
                shade = tuple(round(c+(1-row/h)*18) for c in bg)
                base.line((s,s+row,s+w-1,s+row),(*shade,round(alpha*255)))
        border = tuple(round(c*.76+v*.24) for c,v in zip(bg,ImageColor.getrgb(ink)))
        base.rounded_rectangle(rect,radius,outline=(*border,round(alpha*255)),width=2)
        text = Image.new('RGBA',size)
        draw = ImageDraw.Draw(text)
        update = Image.new('RGBA',size)
        mid = s+h//2
        x = s+2*d.padding
        if self.rail:
            span = (self.rail-2*d.padding)*2
            center = x+span//2
            divider = x+span+2*d.padding
            base.rectangle((divider-1,s+2*d.padding,divider,s+h-2*d.padding),tuple(round(c*.62+v*.38) for c,v in zip(bg,ImageColor.getrgb(ink))))
            if d.show_step:
                number = f'{index:02d}'
                font = face(name,108,True)
                a,b,c,e = font.getbbox(number,anchor='ls')
                offset = 16 if d.progress!='none' else 0
                draw.text((center-(a+c)//2,mid-offset-(b+e)//2),number,accent,font,anchor='ls')
            if d.progress!='none':
                y = mid+(54 if d.show_step else 0)
                count = total if d.progress=='segments' and total<=span//6 else 1
                gap = min(8,span//(count*3)) if count>1 else 0
                for j in range(count):
                    left = x+round(j*(span+gap)/count)
                    right = x+round((j+1)*(span+gap)/count)-gap
                    base.rounded_rectangle((left,y,right-1,y+7),4,border)
                    for layer, step in ((base,index-1),(ImageDraw.Draw(update),index)):
                        end = min(right,x+round(step*(span+gap)/total)-(gap if count>1 else 0))
                        if end>left:
                            layer.rounded_rectangle((left,y,end-1,y+7),4,accent)
            x += 2*self.rail
        rows,_,height = measure(value,name,self.limit)
        y = mid-height//2
        for line,baseline,length in rows:
            start=x+{'left':0,'center':.5,'right':1}[d.text_align]*(2*self.limit-length)
            color=(d.heading_color or ink) if line[0][1].size==80 else (d.text_color or body)
            for word,font in line:
                draw.text((start,y+baseline),word,(*ImageColor.getrgb(color),round(255*text_alpha)),font,anchor='ls')
                start+=font.getlength(word)
        bounds = text.getbbox()
        notes = []
        if not bounds or min(bounds[0]-s,bounds[1]-s,s+w-bounds[2],s+h-bounds[3]) < 0:
            notes.append('Caption ink extends beyond panel or is invisible')
        if height > 2*(self.height-2*d.padding):
            notes.append('Insufficient caption padding')
        if len(rows)>4:
            notes.append('Long caption spans more than four lines')
        self.diagnostics[index] = dict(width=self.width,height=self.height,lines=len(rows),issues=notes)
        return Layers(*(png(im,scale) for im in (panel,mask,text,update)), d.rise,
                      index==1 or not self.active[index-2], index==total or not self.active[index])
