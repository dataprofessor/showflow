"""Single-tab browser appearance, rendered on an isolated page."""
if __package__:
    from .privacy import scrub
    from . import polish
    from .preferences import CHROME_SCALES, DEFAULT_CHROME_SCALE
else:
    from privacy import scrub
    import polish
    from preferences import CHROME_SCALES, DEFAULT_CHROME_SCALE
if __package__:
    from . import captions
    from .layout import Layout
else:
    import captions
    from layout import Layout
from base64 import b64encode
from pathlib import Path
from urllib.parse import urlsplit

HEIGHT={'chrome':88,'safari':52,'none':0}


def address(url):
    u=urlsplit(url)
    if u.scheme not in ('http','https'):
        return u.scheme+':',''
    host=u.netloc.rsplit('@',1)[-1]
    return ('' if u.scheme=='https' else 'http://')+host, '' if u.path=='/' else u.path


class Toolbar:
    def __init__(self,cap,plan):
        self.theme=plan.get("theme","system")
        self.style=plan.get('browser_frame','chrome')
        self.os = plan.get('os', 'mac')
        if self.os not in ('mac', 'ubuntu'):
            raise ValueError('os must be mac or ubuntu')
        if self.os == 'ubuntu' and self.style == 'safari':
            raise ValueError('Safari requires --os mac. Choose Chrome for Ubuntu.')
        self.ui_scale=plan.get('chrome_ui_scale',DEFAULT_CHROME_SCALE) if self.style=='chrome' else 1
        if isinstance(self.ui_scale,bool) or self.ui_scale not in CHROME_SCALES:
            raise ValueError('Chrome UI scale must be 1, 1.25 or 1.5')
        self.height=round(HEIGHT[self.style]*self.ui_scale)
        self.top=self.height*cap.scale
        cap.style=polish.style(plan)
        cap.layout=Layout.from_plan(plan)
        cap.captions=plan.get('captions',False)
        cap.caption_effects=captions.effects(plan)
        cap.caption_text_transparency=captions.transparency(plan.get('caption_text_transparency',.12))
        cap.badge_color=captions.badge_color(plan.get('badge_color',captions.DEFAULT_BADGE_COLOR))
        cap.caption_font=captions.font_name(plan.get('caption_font',captions.DEFAULT_FONT))
        cap.caption_align=captions.alignment(plan.get('caption_align',captions.DEFAULT_ALIGN))
        cap.caption_transparency=captions.transparency(plan.get('caption_transparency',captions.DEFAULT_TRANSPARENCY))
        cap.viewport['height']=1080*cap.scale-self.top
        self.cap=cap
        self.events=[]
        self.icons={}
        self.last=None

    def setup(self,browser):
        if not self.top:
            return
        self.tab=browser.new_page(viewport=dict(width=1920,height=self.height),
                                  device_scale_factor=self.cap.scale,
                                  color_scheme=None if self.theme=="system" else self.theme)
        root = Path(__file__).parent
        file, mime = ('UbuntuSans.ttf', 'ttf') if self.os == 'ubuntu' else ('inter-latin.woff2', 'woff2')
        font = b64encode((root / 'fonts' / file).read_bytes()).decode('ascii')
        html = (root / 'toolbar.html').read_text()
        self.tab.set_content(html.replace('{{OS}}', self.os).replace('{{UI_SCALE}}',str(self.ui_scale))
                             .replace('{{FONT}}', f'data:font/{mime};base64,{font}'))

    def sync(self,page):
        if not self.top or getattr(page,'_native',False):
            return
        host,path=address(page.url)
        title=scrub(page.title())[:256]
        path=scrub(path)
        source=page.evaluate("""() => document.querySelector('link[rel~="icon"]')?.href || ''""")
        key=(host,path,title,source)
        if key==self.last:
            return
        self.last=key
        if self.style=='chrome' and source and source not in self.icons:
            self.icons[source]=page.evaluate("""async url=>{
                if(new URL(url).origin!==location.origin)return '';
                const img=new Image();img.src=url;
                try{
                    await Promise.race([img.decode(),new Promise(r=>setTimeout(r,750))]);
                    if(!img.naturalWidth)return '';
                    const c=document.createElement('canvas');c.width=c.height=48;
                    c.getContext('2d').drawImage(img,0,0,48,48);
                    return c.toDataURL();
                }catch{return ''}
            }""",source)
        self.model=dict(style=self.style,host=host,path=path,
                          title=title or host,icon=self.icons.get(source),back=bool(self.events))
        self.draw(self.model)

    def loading(self,cap,frame):
        if self.style!='chrome':
            return
        for angle in (0,90,180,270):
            self.draw(dict(self.model,loading=True,angle=angle))
            cap.hold(frame,.075)
        self.last=None

    def draw(self,model):
        self.tab.evaluate('m=>window.draw(m)',model)
        self.tab.evaluate('document.fonts.ready')
        data=self.tab.screenshot()
        self.events.append((round(self.cap.elapsed*self.cap.fps),data))

    def interval(self,start,end):
        result=[]
        for at,data in self.events:
            if at>=end:break
            if at<=start:
                result=[(0,data)]
            else:
                result.append((at-start,data))
        return result


def decorate(cmd,filters,work,events,k,top,size=None):
    """Pad exactly once. Switch toolbar on the first frame of the destination."""
    width,height=size or (1920*k,1080*k)
    filters+=f',pad={width}:{height}:0:{top}:color=0x111b30'
    for i,(at,data) in enumerate(events):
        name=f'bar{i}.png'
        if size:
            from io import BytesIO
            from PIL import Image
            with Image.open(BytesIO(data)) as im:
                im.resize((width,top),Image.Resampling.LANCZOS).save(work/name,compress_level=1)
        else:
            (work/name).write_bytes(data)
        idx=cmd.count('-i')
        cmd+=['-i',name]
        filters+=f"[content{i}];[content{i}][{idx}:v]overlay=x=0:y=0:enable='gte(n,{at})'"
    return filters
