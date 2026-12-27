import shutil
import tempfile
from playwright.sync_api import sync_playwright
import unittest
from types import SimpleNamespace
from pathlib import Path
from io import BytesIO
import subprocess
from PIL import Image
from showflow.toolbar import Toolbar, address
from showflow.pipeline import Pipeline
from showflow.capture import Capture
from showflow import captions


class TestToolbar(unittest.TestCase):
    def test_glass_and_fade(self):
        # A striped backdrop reveals blur leakage and changes in opacity.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            stripes=Image.frombytes('L',(320,180),bytes([0]*4+[255]*4)*7200)
            stripes.save(root/'page.png')
            buf=BytesIO()
            Image.new('RGBA',(160,64)).save(buf,'PNG')
            cmd=['ffmpeg','-v','error','-filter_complex_threads','2','-loop','1',
                 '-framerate','30','-i','page.png']
            graph=captions.overlay(cmd,'[0:v]format=yuv420p',root,2,buf.getvalue(),1,
                                   total=3,duration=1,fps=30,**captions.effects({}))
            raw=subprocess.check_output(cmd+['-filter_complex',graph,'-frames:v','30',
                '-pix_fmt','gray','-f','rawvideo','-'],cwd=d)
            frames=Image.frombytes('L',(320,180*30),raw)
            def contrast(n,x=120):
                y=n*180+110
                low,high=frames.crop((x,y,x+32,y+4)).getextrema()
                return high-low
            self.assertGreater(contrast(0),240)
            self.assertLess(contrast(15),10)
            self.assertGreater(contrast(15,8),240)
            self.assertTrue(60<contrast(3)<160)
            self.assertTrue(60<contrast(28)<160)
            self.assertGreater(contrast(29),contrast(28))
        for invalid in ({'caption_blur':-1},{'caption_fade':float('nan')}):
            with self.assertRaises(ValueError):
                captions.effects(invalid)

    def test_clear_panel_preserves_detail(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            stripes=Image.frombytes('L',(640,180),bytes([0]*4+[255]*4)*14400)
            stripes.save(root/'page.png')
            for alpha,expected in [(0,255),(.3,178),(.55,115)]:
                png=captions.subtitle(1,1,'Compare detail',1,[(root/'page.png').read_bytes()],1-alpha)
                cmd=['ffmpeg','-v','error','-filter_complex_threads','2','-i','page.png']
                graph=captions.overlay(cmd,'[0:v]format=yuv420p',root,1,png,1,
                                       caption_blur=0,caption_transparency=1-alpha)
                raw=subprocess.check_output(cmd+['-filter_complex',graph,'-frames:v','1',
                    '-pix_fmt','gray','-f','rawvideo','-'],cwd=d)
                band=Image.frombytes('L',(640,180),raw).crop((310,91,342,96))
                low,high=band.getextrema()
                self.assertAlmostEqual(high-low,expected,delta=3)
                if not alpha:
                    graph=captions.overlay(['-i','page.png'],'[0:v]format=yuv420p',root,1,png,1,
                                           caption_blur=8,caption_transparency=1)
                    self.assertNotIn('gblur',graph)

    def test_default_and_sizes(self):
        cap=SimpleNamespace(viewport={},scale=2)
        bar=Toolbar(cap,{})
        self.assertEqual(bar.os, 'mac')
        with self.assertRaises(ValueError):
            Toolbar(cap, {'os':'ubuntu', 'browser_frame':'safari'})
        with self.assertRaises(ValueError):
            Toolbar(cap, {'os':'bogus'})
        self.assertFalse(cap.captions)
        self.assertEqual((bar.style,bar.top,cap.viewport['height']),('chrome',264,1896))
        for style in ('chrome','safari','none'):
            for captions in (True,False):
                bar=Toolbar(cap,dict(browser_frame=style,captions=captions))
                self.assertEqual(bar.top+cap.viewport['height'],2160)
        for factor,top in [(1,176),(1.25,220),(1.5,264)]:
            self.assertEqual(Toolbar(cap,dict(chrome_ui_scale=factor)).top,top)
        self.assertEqual(Toolbar(cap,dict(browser_frame='safari')).top,104)

    def test_toolbar_typography(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
            page = browser.new_page()
            page.set_content('<title>Streamlit documentation</title>')
            for style, selector in [('chrome', '#title'), ('safari', '#smart span')]:
                cap = SimpleNamespace(viewport={}, scale=2, fps=60, elapsed=0)
                bar = Toolbar(cap, {'browser_frame': style})
                bar.setup(browser)
                bar.sync(page)
                families = bar.tab.locator(selector).evaluate('el => getComputedStyle(el).fontFamily')
                self.assertIn('BlinkMacSystemFont', families)
                self.assertIn('RecorderUI', families)
                self.assertTrue(bar.tab.evaluate("""async () => {
                    const faces = await document.fonts.load('500 13px RecorderUI');
                    return faces.length === 1 && faces[0].status === 'loaded';
                }"""))
            browser.close()

    def test_ubuntu(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
            page = browser.new_page()
            page.set_content('<title>Streamlit documentation</title>')
            for theme in ('dark', 'light'):
                cap = SimpleNamespace(viewport={}, scale=1, fps=60, elapsed=0)
                bar = Toolbar(cap, dict(os='ubuntu', theme=theme))
                bar.setup(browser)
                bar.sync(page)
                tab = bar.tab
                self.assertEqual(tab.locator('.lights').count(), 0)
                self.assertEqual(tab.locator('.window-controls svg').count(), 3)
                self.assertAlmostEqual(tab.locator('.window-controls').bounding_box()['x']+tab.locator('.window-controls').bounding_box()['width'],1905,delta=1)
                client = tab.context.new_cdp_session(tab)
                client.send('DOM.enable')
                client.send('CSS.enable')
                root = client.send('DOM.getDocument')['root']['nodeId']
                for selector in ('#title', '#location'):
                    node = client.send('DOM.querySelector', dict(nodeId=root, selector=selector))
                    fonts = client.send('CSS.getPlatformFontsForNode', node)['fonts']
                    self.assertEqual(fonts[0]['familyName'], 'Ubuntu Sans')
            browser.close()

    def test_address(self):
        self.assertEqual(address('https://name:password@example.org/start?q=private#x'),('example.org','/start'))
        self.assertEqual(address('https://docs.streamlit.io/'),('docs.streamlit.io',''))

    def test_caption_vertical_centers(self):
        from showflow.layout import Layout
        from PIL import ImageFont
        buf=BytesIO()
        Image.new('RGB',(320,180),'black').save(buf,'JPEG')
        for k in (1,2):
            for name,family in captions.FONTS.items():
                counter=ImageFont.truetype(family,22*k)
                split=22*k+round(counter.getlength('02 / 12'))+16*k
                for layout in (None,Layout.from_plan(dict(browser_padding='6%'))):
                    for text in ('Install Streamlit','Try `st.slider` today.'):
                        with self.subTest(font=name,scale=k,layout=layout,text=text):
                            data=captions.subtitle(2,12,text,k,[buf.getvalue()],1,
                                                   caption_font=name,layout=layout)
                            image=Image.open(BytesIO(data))
                            w,h=image.size
                            badge=image.crop((0,0,split,h))
                            self.assertEqual(badge.getpixel((14*k,h//2)),(200,38,52,255))
                            self.assertIn((255,255,255,255),badge.get_flattened_data())
                            digits=badge.convert('RGBa').getchannel('G').point(lambda g: 255 if g>38 else 0)
                            body=image.crop((split,0,w,h))
                            for mask in (badge.getchannel('A'),digits,body.getchannel('A')):
                                _,top,_,bottom=mask.getbbox()
                                self.assertLessEqual(abs(top-(h-bottom)),1)
                                self.assertGreater(top,0)

    def test_badge_color(self):
        buf=BytesIO()
        Image.new('RGB',(320,180),'black').save(buf,'JPEG')
        for value,rgb in [('red',(200,38,52)),('dataprofessor-blue',(58,142,238)),
                          ('#3a8eee',(58,142,238)),('#005533',(0,85,51))]:
            data=captions.subtitle(2,12,'Caption',1,[buf.getvalue()],1,badge=value)
            with Image.open(BytesIO(data)) as img:
                self.assertEqual(img.getpixel((14,32)),(*rgb,255))
                self.assertIn((255,255,255,255),img.crop((0,0,110,64)).get_flattened_data())
        for invalid in [None,'pink','#gg0000','#FF00']:
            with self.assertRaises(ValueError):
                captions.badge_color(invalid)

    def test_caption_fonts(self):
        buf=BytesIO()
        Image.new('RGB',(320,180),'black').save(buf,'JPEG')
        for scale in (1,2):
            def render(**opts):
                return captions.subtitle(1,2,'Try `st.slider` for numeric input.',scale,[buf.getvalue()],**opts)
            images={name:render(caption_font=name) for name in captions.FONTS}
            self.assertEqual(images['dejavu'],render())
            self.assertEqual(len(set(images.values())),len(captions.FONTS))
            with self.assertRaises(ValueError):
                render(caption_font='unknown')

    def test_adaptive_caption(self):
        def sample(color):
            buf=BytesIO()
            Image.new('RGB',(320,180),color).save(buf,'JPEG')
            return buf.getvalue()
        dark,light=sample('#101217'),sample('#fafafa')
        for page,other,expected in [(dark,light,249),(light,dark,14)]:
            data=captions.subtitle(1,2,'A readable caption',2,[page,other,page])
            with Image.open(BytesIO(data)) as overlay:
                r,g,b,a=overlay.getpixel((12,64))
                self.assertEqual((r,a),(expected,round(255*.58)))
                self.assertEqual(overlay.getpixel((0,0))[3],0)
                self.assertTrue(any(abs(px[0]-r)>200 and px[3]==255
                                    for px in overlay.get_flattened_data()))

    def test_caption_transparency(self):
        buf=BytesIO()
        Image.new('RGB',(320,180),'white').save(buf,'JPEG')
        for value,alpha in [(0,255),('17%',212),(.25,191),("30%",178),('100%',0)]:
            data=captions.subtitle(1,2,'Example',1,[buf.getvalue()],value)
            with Image.open(BytesIO(data)) as overlay:
                self.assertEqual(overlay.getpixel((6,32))[3],alpha)
                self.assertIn((255,255,255,255),overlay.get_flattened_data())
        for invalid in [True,-1,1.1,'101%','nan']:
            with self.assertRaises(ValueError):
                captions.transparency(invalid)

    def test_code_and_top_alignment(self):
        text='Run `pip install streamlit`, then `streamlit hello`.'
        self.assertEqual(captions.caption_runs(text),[('Run ',False),('pip install streamlit',True),
            (', then ',False),('streamlit hello',True),('.',False)])
        self.assertEqual(captions.caption_runs('A ` mark'),[('A ` mark',False)])
        buf=BytesIO()
        page=Image.new('RGB',(320,180),'white')
        page.paste('black',(0,0,320,90))
        page.save(buf,'JPEG')
        for k in (1,2):
            png=captions.subtitle(1,2,text,k,[buf.getvalue()],align='top-right')
            with Image.open(BytesIO(png)) as image:
                self.assertEqual(image.getpixel((6*k,32*k))[0],249)
            for align,ink in [('top-center',21),('center',255)]:
                code=captions.subtitle(1,2,'`st.slider`',k,[buf.getvalue()],caption_transparency=.35,align=align)
                with Image.open(BytesIO(code)) as image:
                    # Only inspect the code, excluding the colored step counter.
                    pixels=image.crop((180*k,0,image.width,image.height)).get_flattened_data()
                    self.assertIn((ink,ink,ink,255),pixels)
                    self.assertTrue(all(max(px[:3])-min(px[:3])<=1 for px in pixels if px[3]==255))
            for top in (0,52*k,88*k):
                with tempfile.TemporaryDirectory() as d:
                    result=captions.overlay([], '',Path(d),1,png,k,align='top-right',top=top)
                    self.assertIn(f'overlay=x=W-w-{28*k}:y={top+28*k}',result)

    def test_caption_placement_and_cache(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            plan=dict(steps=[{}],encoder='cpu',captions=True,cache_dir=root/'cache',browser_frame='none')
            for index,side in enumerate(('left','center','right','top-left','top-center','top-right','left')):
                work=root/str(index)
                work.mkdir()
                plan['caption_align']=side
                cap=Pipeline(work,1,30,plan,False)
                cap.icons={}
                cap.toolbar=Toolbar(cap,plan)
                buf=BytesIO()
                Image.new('RGB',(1920,1080),'white').save(buf,'JPEG')
                cap.hold(cap.add(buf.getvalue()),.2)
                cap.chapters.append((0,.2,'Placement test'))
                out=work/'test.mp4'
                try:
                    cap.submit()
                    cap.close()
                    cap.render(out)
                    self.assertEqual(cap.hits,int(index==6))
                finally:
                    cap.abort()
                y=60 if side.startswith('top-') else 1020
                side=side.split('-')[-1]
                row=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),
                    '-vf',f'crop=1920:2:0:{y},format=gray','-frames:v','1','-f','rawvideo','-'])[:1920]
                pixels=[x for x,y in enumerate(row) if y<150]
                left,right=min(pixels),1919-max(pixels)
                if side=='center':
                    self.assertAlmostEqual(left,right,delta=2)
                else:
                    self.assertAlmostEqual(left if side=='left' else right,28,delta=2)
        with self.assertRaises(ValueError):
            captions.alignment('invalid')

    def test_switch_and_caption(self):
        with tempfile.TemporaryDirectory() as d:
            plan=dict(steps=[{}],encoder='cpu',captions=True)
            cap=Pipeline(d,1,60,plan,False)
            cap.toolbar=Toolbar(cap,plan)
            for n,color in [(0,'red'),(6,'blue')]:
                b=BytesIO()
                Image.new('RGB',(1920,cap.toolbar.top),color).save(b,'PNG')
                cap.toolbar.events.append((n,b.getvalue()))
            b=BytesIO()
            Image.new('RGB',(1920,cap.viewport['height']),'white').save(b,'JPEG')
            cap.hold(cap.add(b.getvalue()),.2)
            cap.chapters.append((0,.2,'Caption test'))
            path=Path(d)/'test.mp4'
            try:
                cap.submit()
                cap.close()
                cap.render(path)
            finally:
                cap.abort()
            data=subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-vf',
                'scale=480:270,format=rgb24','-f','rawvideo','-'])
            frames=Image.frombytes('RGB',(480,270*12),data)
            for n in range(12):
                r,g,b=frames.getpixel((3,n*270+10))
                self.assertTrue(r>210 if n<6 else b>210)
                # Full-width page, including both lower corners and below the subtitle.
                for x,y in [(1,120),(478,120),(1,254),(478,254),(240,269)]:
                    self.assertGreater(min(frames.getpixel((x,n*270+y))),245)
                self.assertGreater(min(frames.getpixel((240,n*270+248))),245)
                self.assertAlmostEqual(frames.getpixel((40,n*270+248))[0],115,delta=8)

    def test_classic_caption_edges(self):
        with tempfile.TemporaryDirectory() as d:
            cap=Capture(d)
            cap.toolbar=Toolbar(cap,dict(captions=True,browser_frame='none'))
            buf=BytesIO()
            Image.new('RGB',(1920,1080),'white').save(buf,'JPEG')
            cap.hold(cap.add(buf.getvalue()),.25)
            buf=BytesIO()
            Image.new('RGB',(1920,1080),'black').save(buf,'JPEG')
            cap.hold(cap.add(buf.getvalue()),.25)
            cap.chapters=[(0,.25,'First scene'),(.25,.5,'Second scene')]
            cap.close()
            path=Path(d)/'classic.mp4'
            cap.render(path)
            for timestamp in ('0.1','0.35'):
                data=subprocess.check_output(['ffmpeg','-v','error','-ss',timestamp,'-i',str(path),
                    '-frames:v','1','-vf','scale=480:270,format=gray','-f','rawvideo','-'])
                frame=Image.frombytes('L',(480,270),data)
                for xy in [(0,252),(479,252),(240,269)]:
                    expected=255 if timestamp=='0.1' else 0
                    self.assertLess(abs(frame.getpixel(xy)-expected),10)
                # Sample the plate above the text, away from glyph edges.
                self.assertAlmostEqual(frame.getpixel((240,248)),expected,delta=8)
                self.assertAlmostEqual(frame.getpixel((40,248)),115 if expected else 145,delta=8)

