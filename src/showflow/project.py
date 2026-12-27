"""Portable capture storage. Contains images and timing, never executable steps."""
import hashlib
import json
import shutil
from pathlib import Path
from io import BytesIO
from PIL import Image

if __package__:
    from .layout import SPECTRUM
else:
    from layout import SPECTRUM


class Project:
    def __init__(self, output, cap, plan, layered):
        self.root=output.with_suffix('.project')
        self.root.mkdir(mode=0o700)
        self.assets=self.root/'capture'
        self.assets.mkdir()
        self.info=dict(**vars(cap.layout),version=1,scale=cap.scale,fps=cap.fps,top=cap.toolbar.top,
                       qa='privacy' if plan.get('qa')=='privacy' else bool(plan.get('qa')),style=cap.style,height=cap.viewport['height'],layered=layered,
                       captions=cap.captions,caption_style=cap.caption_style,caption_design=cap.caption_design,**cap.caption_effects,badge_color=cap.badge_color,caption_text_transparency=cap.caption_text_transparency,caption_transparency=cap.caption_transparency,caption_font=cap.caption_font,caption_align=cap.caption_align,
                       os=cap.toolbar.os,frame=cap.toolbar.style,
                       cursor=plan['cursor_style'],scenes=[])
        if plan.get("background") in SPECTRUM["light"]:
            self.info.update(background=plan["background"], background_theme=plan.get("background_theme") or "dark")
        if 'keyboard_volume' in plan:
            self.info['keyboard_volume']=plan['keyboard_volume']
        self.timeline=[]
        self.cap=cap
        if cap.layout.background.startswith('image:'):
            if __package__:
                from .layout import ART
            else:
                from layout import ART
            self.info['art']=self.store(ART[cap.layout.background],'.png')
        self.captions=[]
        self.actions=[]
        self.shots=[]
        shutil.copyfile(Path(__file__).with_name('editor.html'),self.root/'editor.html')

    def store(self,data,ext):
        key=hashlib.sha256(data).hexdigest()
        path=self.assets/(key+ext)
        if not path.exists():
            path.write_bytes(data)
        return key

    def atlas(self,style,icons):
        mapping=self.info.setdefault('sprites',{})
        mapping[style]={}
        for name,raw in icons.items():
            buf=BytesIO()
            Image.frombytes('RGBA',(144,144),raw).save(buf,'PNG')
            mapping[style][name]=self.store(buf.getvalue(),'.png')

    def scene(self,frames,unique,bars):
        for data in unique.values():
            self.store(data,'.jpg')
        runs=[]
        for key,cursor in frames:
            if runs and runs[-1][1:]==[key.hex(),cursor]:
                runs[-1][0]+=1
            else:
                runs.append([1,key.hex(),cursor])
        i=len(self.timeline)
        self.info['scenes'].append(dict(runs=runs,bars=[[at,self.store(data,'.png')] for at,data in bars]))
        self.timeline.append(dict(scene=i+1,action=self.actions[i],caption=self.captions[i],
                                  speed=1,hold=0,enabled=True,**self.shots[i]))

    def classic(self):
        cap=self.cap
        clock=0
        pos=0
        samples=getattr(cap,'cursor_samples',{})
        cursor=None
        for start,end,_ in cap.chapters:
            frames=[]
            unique={}
            ids={}
            while pos<len(cap.timeline) and clock<end-1e-7:
                i,d=cap.timeline[pos]
                pos+=1
                cursor_override=getattr(cap,'cursor_overrides',{}).get(pos-1)
                if i not in ids:
                    data=(cap.root/f'{i}.jpg').read_bytes()
                    ids[i]=hashlib.sha256(data).digest()
                    unique[ids[i]]=data
                key=ids[i]
                n=round(clock*cap.fps)
                clock+=d
                cursor=cursor_override or samples.get(i,cursor)
                frames.extend([(key,cursor)]*(round(clock*cap.fps)-n))
            native=self.shots[len(self.timeline)].get("native")
            bars=[] if native else cap.toolbar.interval(round(start*cap.fps),round(end*cap.fps))
            self.scene(frames,unique,bars)

    def finish(self):
        if not self.info['layered'] or hasattr(self.cap,'cursor_samples'):
            self.classic()
        evidence = self.info.get("evidence")
        if evidence and evidence["authenticity"] == "strict":
            if __package__:
                from .evidence import audit
            else:
                from evidence import audit
            evidence["warnings"].extend(audit(self.root, self.info))
        (self.root/'project.json').write_text(json.dumps(self.info))
        (self.root/'timeline.json').write_text(json.dumps(self.timeline,indent=2))
