"""A compact subtitle overlay shared by live and offline rendering."""
import re
import json
if __package__:
    from .themes import THEMES, themed
    from .caption_content import plain
else:
    from themes import THEMES, themed
    from caption_content import plain
from io import BytesIO
from math import ceil
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageStat
from statistics import median


DEFAULT_BADGE_COLOR = '#C82634'
BADGE_COLORS = {'red': DEFAULT_BADGE_COLOR, 'dataprofessor-blue': '#3A8EEE'}


def badge_color(value):
    if isinstance(value, str):
        value = BADGE_COLORS.get(value.strip().lower(), value.strip())
        if re.fullmatch(r'#[0-9a-fA-F]{6}', value):
            return value.upper()
    raise ValueError('Choose red, dataprofessor-blue or a #RRGGBB color')


DEFAULT_FONT = 'dejavu'
FONT_DIR = Path(__file__).with_name('fonts')
FONTS = {
    'dejavu': FONT_DIR / 'DejaVuSans.ttf',
    'inter': FONT_DIR / 'inter-latin.woff2',
    'ubuntu': FONT_DIR / 'UbuntuSans.ttf',
    'serif': FONT_DIR / 'DejaVuSerif.ttf',
    'mono': FONT_DIR / 'DejaVuSansMono.ttf',
    'bold': FONT_DIR / 'DejaVuSans-Bold.ttf',
}


CODE_FONT = FONT_DIR / 'DejaVuSansMono-Bold.ttf'


def check_fonts(names):
    for path in {CODE_FONT, *(FONTS[font_name(name)] for name in names)}:
        try:
            ImageFont.truetype(path, 18)
        except OSError as exc:
            raise RuntimeError(f"Cannot load bundled font {path.name}. Reinstall Showflow.") from exc


def font_name(value):
    if not isinstance(value,str) or value not in FONTS:
        raise ValueError('Choose a caption font from ' + ', '.join(FONTS))
    return value


DEFAULT_TRANSPARENCY = 0.50
DEFAULT_ALIGN = 'center'
SIDES = ('left', 'center', 'right')
ALIGNMENTS = ("auto",) + SIDES + tuple(f'{edge}-{side}' for edge in ('top','bottom') for side in SIDES)


def alignment(value):
    if value not in ALIGNMENTS:
        raise ValueError('Choose a caption alignment from ' + ', '.join(ALIGNMENTS))
    return value


def transparency(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError('Expected a fraction or percentage for caption transparency')
    s = str(value).strip()
    fraction = float(s.removesuffix('%')) / (100 if s.endswith('%') else 1)
    if not 0 <= fraction <= 1:
        raise ValueError('Caption transparency must be between 0 and 1 or 0% and 100%')
    return fraction


def effect_value(value, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)) or not 0 <= float(value) <= maximum:
        raise ValueError(f'Expected a number from 0 to {maximum}')
    return float(value)


def effects(plan):
    return dict(caption_blur=effect_value(plan.get('caption_blur', 8), 32),
                caption_fade=effect_value(plan.get('caption_fade', .18), 2))


def design(style, settings):
    if __package__:
        from .lower_third import Design
    else:
        from lower_third import Design
    if style not in ('compact','lower-third'):
        raise ValueError('Choose compact or lower-third captions')
    if not isinstance(settings,dict) or settings.keys()-Design.__dataclass_fields__.keys():
        raise ValueError('Unknown caption design option')
    return Design(**settings)


def configure(cap, plan):
    plan=themed(plan)
    cap.captions=plan.get('captions',False)
    cap.caption_style=plan.get('caption_style','compact')
    cap.caption_design=plan.get('caption_design',{})
    design(cap.caption_style, cap.caption_design)
    lower=cap.caption_style=='lower-third'
    cap.caption_effects=effects(plan)
    cap.caption_text_transparency=transparency(plan.get('caption_text_transparency',0 if lower else .12))
    cap.badge_color=badge_color(plan.get('badge_color',DEFAULT_BADGE_COLOR))
    cap.caption_font=font_name(plan.get('caption_font','inter' if lower else DEFAULT_FONT))
    cap.caption_align=alignment(plan.get('caption_align',DEFAULT_ALIGN))
    cap.caption_transparency=transparency(plan.get('caption_transparency',.17 if lower else DEFAULT_TRANSPARENCY))
    cap.caption_sequence=None
    if lower and cap.captions and isinstance(plan.get('steps'),list):
        prepare_sequence(cap,plan['steps'],plan.get('_override_font',False))


def prepare_sequence(cap,steps,override=False):
    if cap.caption_style=='lower-third':
        if __package__:
            from .lower_third import Sequence
        else:
            from lower_third import Sequence
        cap.caption_sequence=Sequence(design(cap.caption_style,cap.caption_design),steps,cap.caption_font,override)


def style_flags(parser):
    parser.add_argument('--caption-theme',choices=tuple(THEMES))
    parser.add_argument('--caption-style',choices=('compact','lower-third'))
    parser.add_argument('--caption-design',type=json.loads,help='Lower-third settings as a JSON object')


def text_flag(parser):
    parser.add_argument('--caption-text-transparency',type=transparency,
                        help='Transparency of caption prose and code, e.g. 12%%')


def add_caption_flags(parser):
    text_flag(parser)
    style_flags(parser)
    parser.add_argument('--caption-blur', type=float, help='Backdrop blur in 1080p pixels (default 8, 0 disables)')
    parser.add_argument('--caption-fade', type=float, help='Seconds per fade between captions (default 0.18, 0 disables)')
    parser.add_argument('--badge-color', '--caption-badge-color', type=badge_color,
                        help='Step badge color: red (default), dataprofessor-blue or #RRGGBB')
    parser.add_argument('--caption-font', choices=tuple(FONTS),
                        help='Typeface for captions and counters (default dejavu)')
    parser.add_argument('--caption-align', '--caption-alignment', choices=ALIGNMENTS,
                        help='Position the caption inside the page (default bottom center)')
    parser.add_argument('--caption-opacity', dest='caption_transparency', type=lambda v: 1-transparency(v),
                        help='Container opacity from 0 to 1 or a percentage')
    parser.add_argument('--caption-transparency', type=transparency,
                        help='Background transparency from 0 to 1, e.g. 0.35 or 35%% (default 50%%)')


def backdrop_level(samples, align=DEFAULT_ALIGN):
    """Choose once per scene so scrolling cannot make the overlay flicker."""
    levels = []
    for data in samples:
        with Image.open(BytesIO(data)) as frame:
            frame.draft('L', (160, 90))
            w, h = frame.size
            # Include the surroundings, so a narrow code block or footer
            # does not dictate the palette of an otherwise light page.
            y = 0 if align.startswith('top-') else h*3//4
            area = frame.crop((w//10, y, w-w//10, y+h//4)).convert('L')
            levels.append(ImageStat.Stat(area).median[0])
    return median(levels)


def dark_page(samples, align=DEFAULT_ALIGN):
    return backdrop_level(samples, align) < 128


def caption_runs(text):
    """Keep punctuation and spaces intact. Only paired backticks mark code."""
    parts = re.split(r'`([^`\n]+)`', text)
    return [(part, bool(i % 2)) for i, part in enumerate(parts) if part]


def centered_baseline(runs, mid):
    """Center the visible ink, keeping prose and inline code on one baseline."""
    bounds = []
    for part, face in runs:
        mask, offset = face.getmask2(part, anchor='ls')
        box = mask.getbbox()
        if box:
            bounds.append((offset[1] + box[1], offset[1] + box[3]))
    if not bounds:
        return mid
    top = min(a for a, _ in bounds)
    bottom = max(b for _, b in bounds)
    return mid - (top + bottom) // 2


def subtitle(index, total, text, scale, samples, caption_transparency=DEFAULT_TRANSPARENCY,
             *, align=DEFAULT_ALIGN, layout=None, caption_font=DEFAULT_FONT,
             badge=DEFAULT_BADGE_COLOR, text_transparency=0, sequence=None):
    if sequence and text:
        return sequence.render(index,total,text,scale,caption_font,backdrop_level(samples,align),
                               1-transparency(caption_transparency),1-transparency(text_transparency))
    text = plain(text)
    if not text.strip():
        return b''
    k = scale
    family = FONTS[font_name(caption_font)]
    font = ImageFont.truetype(family, 30*k)
    small = ImageFont.truetype(family, 22*k)
    mono = ImageFont.truetype(CODE_FONT, 29*k) if '`' in text else None
    runs = [(part, mono if code else font) for part,code in caption_runs(text)]
    length = sum(face.getlength(part) for part,face in runs)
    if len(text.splitlines()) > 1 or length > 1600*k:
        raise ValueError('Shorten caption: ' + text)
    number = f'{index:02} / {total:02}'
    gap = 18*k
    inset = 22*k
    badge_right = inset + ceil(small.getlength(number)) + 12*k
    width = 2*ceil((badge_right + gap + length + inset)/2)
    # Tighten only the capsule, preserving the type size and baseline.
    height = 64*k
    if layout and layout.browser_padding and (layout.caption_position != 'overlay' or not align.startswith('top-')):
        height = max(48,min(64,layout.browser_padding-16))*k
    alpha = round(255 * (1 - transparency(caption_transparency)))
    level = backdrop_level(samples, align)
    background = (249,250,252,alpha) if level < 128 else (14,14,16,alpha)
    # Choose ink against the composited surface, including the scene behind it.
    blended = level + (background[1] - level) * alpha / 255
    ink = 'white' if blended < 120 else '#151515'
    image = Image.new('RGBA', (width, height))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width-1, height-1), 6*k, fill=background)
    mid = height//2
    # The badge stays opaque even when the caption background is transparent.
    half = min(19*k, mid-7*k)
    draw.rounded_rectangle((inset-12*k, mid-half, badge_right-1, mid+half-1),
                           radius=4*k, fill=badge_color(badge))
    number_y = centered_baseline([(number, small)], mid)
    draw.text((inset,number_y), number, font=small, fill='white', anchor='ls')
    x = badge_right + gap
    baseline = centered_baseline(runs, mid)
    # Replace glyph pixels with translucent ink so the live backdrop shows
    # through the letters too. The number badge retains its own contrast.
    ink=(*ImageColor.getrgb(ink),round(255*(1-transparency(text_transparency))))
    for part,face in runs:
        draw.text((x,baseline), part, font=face,
                  fill=ink, anchor='ls')
        x += face.getlength(part)
    buf = BytesIO()
    image.save(buf, 'PNG')
    return buf.getvalue()


def overlay(cmd, filters, work, index, image, scale, interval=None, *, fps=60, total=1, duration=None,
            caption_blur=0, caption_fade=0, caption_transparency=0, align=DEFAULT_ALIGN, top=0, layout=None):
    if not image:
        return filters
    name = f'caption-{index}.png'
    card = None if isinstance(image,bytes) else image
    if card:
        image = card.panel
    (work/name).write_bytes(image)
    stream = cmd.count('-i')
    cmd.extend(['-i',name])
    label = f'[sub{index}]'
    margin = 28*scale
    side = alignment(align).split('-')[-1]
    y = str(top + margin) if align.startswith('top-') else f'H-h-{margin}'
    x = {'left': str(margin), 'center': '(W-w)/2', 'right': f'W-w-{margin}'}[side]
    if layout and layout.browser_padding:
        left,pad,width,height=layout.geometry(scale)
        if layout.caption_position!='overlay':
            y = f'({pad}-h)/2' if layout.caption_position=='above' else f'H-({pad}+h)/2'
            if side=='left':
                x=f'min({left},(W-w)/2)'
            elif side=='right':
                x=f'W-w-min({left},(W-w)/2)'
        else:
            y = str(pad+round(top*height/(1080*scale))+margin) if align.startswith('top-') else f'H-h-{pad+margin}'
            if side=='left':
                x=f'min({left+margin},(W-w)/2)'
            elif side=='right':
                x=f'W-w-min({left+margin},(W-w)/2)'
        x=f"'{x}'"
    if card and layout and layout.caption_position != 'overlay':
        with Image.open(BytesIO(image)) as png:
            edge=max(8*scale,(pad-png.height)//2)
        y=str(edge) if layout.caption_position=='above' else f'H-h-{edge}'
    start, end = interval or (0, duration)
    first = ceil(start * fps - 1e-6)
    stop = ceil(end * fps - 1e-6) if end is not None else first
    # Keep at least half of a short scene fully readable.
    fade = min(round(caption_fade * fps), (stop - first) // 4)
    # Preserve sharp scene detail through low-opacity panels. A fully clear
    # panel must leave background pixels untouched, including during a fade.
    opacity = 1 - transparency(caption_transparency)
    caption_blur *= opacity ** 2
    if card and fade and card.rise and card.enter:
        y = f"'{y}+{10*scale}*clip(1-(t-{start})*{fps}/{fade},0,1)^2'"
    if card or caption_blur or (fade and total > 1):
        with Image.open(BytesIO(image)) as png:
            w, h = png.size
        # Use the same coordinates for the sampled backdrop and the final overlay.
        def crop_expr(expr):
            names = {'W':'iw','H':'ih','w':'ow','h':'oh'}
            return re.sub(r'\b[WHwh]\b',lambda m:names[m[0]],expr)
        mask_name = f'mask-{index}.png'
        if card:
            (work/mask_name).write_bytes(card.mask)
        else:
            mask = Image.new('L', (w,h))
            ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1), 6*scale, fill=255)
            mask.save(work/mask_name)
        cmd.extend(['-i', mask_name])
        filters += (f',split=2{label}[patch{index}];[patch{index}]'
                    f'crop={w}:{h}:{crop_expr(x)}:{crop_expr(y)}')
        if caption_blur:
            filters += f',gblur=sigma={caption_blur*scale}:steps=2'
            if interval:
                filters += f":enable='between(t,{start},{end})'"
        filters += f'[glass{index}];[glass{index}][{stream}:v]overlay=0:0'
        if card:
            # Keep the glass and completed segments steady while the ink changes.
            for key, layer in (('progress',card.progress),('text',card.text)):
                path=f'{key}-{index}.png'
                (work/path).write_bytes(layer)
                source=cmd.count('-i')
                cmd.extend(['-framerate',str(fps),'-i',path])
                tag=f'{key}{index}'
                filters+=f'[under{tag}];[{source}:v]format=rgba'
                # Repeat decoded pixels on the scene clock, never decode a PNG per frame.
                if fade:
                    repeats = fade if key=='progress' else stop-first-1
                    filters+=f',loop=loop={repeats}:size=1:start=0'
                if fade and not card.enter:
                    filters+=f',fade=t=in:s=0:n={fade}:alpha=1'
                if fade and key=='text' and not card.leave:
                    filters+=f',fade=t=out:s={stop-first-fade}:n={fade}:alpha=1'
                if first:
                    filters+=f',setpts=PTS+{first}'
                filters+=f'[{tag}];[under{tag}][{tag}]overlay=0:0'
        filters+=f'[ink{index}];[ink{index}][{stream+1}:v]alphamerge'
        if fade and (card.enter if card else index > 1):
            filters += f',fade=t=in:s={first}:n={fade}:alpha=1'
        if fade and (card.leave if card else index < total):
            filters += f',fade=t=out:s={stop-fade}:n={fade}:alpha=1'
        filters += f'[card{index}];{label}[card{index}]overlay=x={x}:y={y}'
    else:
        filters += f'{label};{label}[{stream}:v]overlay=x={x}:y={y}'
    if interval:
        start,end = interval
        filters += f":enable='gte(t,{start})*lt(t,{end})'"
    return filters
