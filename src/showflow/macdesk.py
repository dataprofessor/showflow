"""Mac presentation for padded desktop recordings. No system settings are changed."""
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

WORKBENCH="""
.part.titlebar .menubar, .part.titlebar .window-controls-container,
.part.titlebar .window-appicon { display:none!important }
.part.titlebar .titlebar-left::before {
 content:""; display:block; width:12px; height:12px; flex:none;
 border-radius:50%; background:#ff5f57; margin:0 54px 0 14px;
 box-shadow:20px 0 #febc2e,40px 0 #28c840
}
.part.titlebar,.part.sidebar .title,.part.panel .title {
 font-family:Inter,system-ui,sans-serif!important; letter-spacing:-.012em
}
"""

def style_editor(page):
    page.add_style_tag(content=WORKBENCH)
    page.evaluate('document.fonts.ready')


@lru_cache(maxsize=12)
def menu(app,k,clock):
    """Render the desktop menu independently of the window camera."""
    s=6
    glass=(10,6,30,125)
    ink=(250,252,255,247)
    im=Image.new('RGBA',(1920*s,36*s),glass)
    d=ImageDraw.Draw(im)
    def box(*vals):
        return tuple(round(x*s) for x in vals)
    def face(weight):
        font=ImageFont.truetype(str(Path(__file__).with_name('fonts')/'inter-latin.woff2'),17*s)
        font.set_variation_by_axes([18,weight])
        return font
    regular,bold=face(485),face(720)
    def path(points,width=1.7):
        coords=[box(x,y) for x,y in points]
        d.line(coords,ink,round(width*s),joint='curve')
        for x,y in (points[0],points[-1]):
            r=width/2
            d.ellipse(box(x-r,y-r,x+r,y+r),ink)
    # Use only a locally available Apple glyph. Never draw a substitute logo.
    x=24
    for name in ("Helvetica.ttc", "LucidaGrande.ttc"):
        try:
            apple=ImageFont.truetype("/System/Library/Fonts/"+name,21*s)
        except OSError:
            continue
        glyph=apple.getmask("\uf8ff")
        if glyph.getbbox() and bytes(glyph)!=bytes(apple.getmask("\u0378")):
            d.text(box(34,18),"\uf8ff",ink,apple,anchor="mm")
            x=69
            break
    names={'Code':'File Edit Selection View Go Run Terminal Window Help',
           'Chrome':'File Edit View History Bookmarks Profiles Tab Window Help',
           'Safari':'File Edit View History Bookmarks Window Help'}
    names['Terminal']='Shell Edit View Window Help'
    for n,label in enumerate([app,*names.get(app,'File Edit View Window Help').split()]):
        f=regular if n else bold
        d.text(box(x,24),label,'white',f,anchor='ls')
        x+=f.getlength(label)/s+26
    # Normalize earlier saved captures to the same short local date style.
    parts=clock.split()
    if len(parts)==4 and parts[2].isdigit() and parts[1].isalpha():
        clock=f'{parts[0]} {int(parts[2])} {parts[1]}  {parts[3]}'
    d.text(box(1902,24),clock,ink,regular,anchor='rs')
    x=round(1872-regular.getlength(clock)/s)
    # Control Center and Spotlight
    for y in (13,23):
        d.rounded_rectangle(box(x-16,y-3.5,x,y+3.5),3.5*s,ink)
        a=x-(12 if y==13 else 4)
        d.ellipse(box(a-2.3,y-2.3,a+2.3,y+2.3),glass)
    x-=55
    d.ellipse(box(x-6.2,10,x+6.2,22.4),outline=ink,width=11)
    path([(x+4.5,21),(x+9,25.5)],2.2)
    # Wi-Fi and charging battery
    x-=45
    for r in (9,14.4):
        d.arc(box(x-r,25-r,x+r,25+r),222,318,ink,18)
    d.pieslice(box(x-4,21,x+4,29),220,320,ink)
    x-=53
    d.rounded_rectangle(box(x-13,11,x+13,25),3.5*s,outline=ink,width=8)
    path([(x+15.5,16.5),(x+15.5,19.5)],1.8)
    d.rounded_rectangle(box(x-10.6,13.5,x+7,22.5),1.3*s,ink)
    bolt=[box(x+a,b) for a,b in [(3,8),(-4,19),(0,19),(-2,27),(6,16),(2,16)]]
    d.line(bolt+[bolt[0]],glass,13,joint='curve')
    d.polygon(bolt,ink)
    # Input source, user, Bluetooth, sound, cloud sync and app grid.
    x-=52
    d.rounded_rectangle(box(x-14,8,x+14,28),6*s,ink)
    d.text(box(x,24),'A',glass,regular,anchor='ms')
    x-=47
    d.ellipse(box(x-9,9,x+9,27),outline=ink,width=11)
    d.ellipse(box(x-3.3,12,x+3.3,18.6),ink)
    d.ellipse(box(x-6,20,x+6,26),ink)
    x-=42
    path([(x-5,13),(x+5,22),(x,27),(x,9),(x+5,14),(x-5,23)])
    x-=48
    d.polygon([box(x+a,b) for a,b in [(-10,14),(-6,14),(0,9),(0,27),(-6,22),(-10,22)]],ink)
    for r in (5,9,13):
        d.arc(box(x-r,18-r,x+r,18+r),318,402,ink,10)
    x-=49
    for a,b,r in [(-7,19,5),(0,16,8),(7,19,5)]:
        d.ellipse(box(x+a-r,b-r,x+a+r,b+r),ink)
    d.rectangle(box(x-7,18,x+7,24),ink)
    x-=48
    for a in (-9,-3,3,9):
        for y in (12,18,24):
            d.ellipse(box(x+a-1.3,y-1.3,x+a+1.3,y+1.3),ink)
    return im.resize((1920*k,36*k),Image.Resampling.LANCZOS)
