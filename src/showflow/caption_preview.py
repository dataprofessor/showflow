"""Single-frame previews with exactly the same glass and ink compositor as export."""
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace

from PIL import Image, ImageDraw, ImageFont

from . import captions
from .credentials import child_env
from .privacy import clean


def render(source, at, output, configs, heading, text, step, total):
    path = Path(output)
    if path.exists():
        raise FileExistsError(path)
    if path.suffix.lower()!='.png' or not 0<=at<float('inf') or not 1<=len(configs)<=12:
        raise ValueError("Choose a PNG, a nonnegative time and up to 12 themes")
    if type(step)!=int or type(total)!=int or not 1<=step<=total<=9999:
        raise ValueError("Choose a step between 1 and total")
    content=clean(dict(heading=heading,text=text)) if heading or text else None
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        env=child_env()
        subprocess.run(['ffmpeg','-v','error','-ss',str(at),'-i',str(Path(source).resolve(strict=True)),
                        '-frames:v','1','-vf','scale=1920:1080:force_original_aspect_ratio=decrease:'
                        'force_divisible_by=2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:0x101820,setsar=1',
                        'frame.png'],check=True,cwd=tmp,env=env)
        if not (work/'frame.png').exists():
            raise ValueError("No frame at this timestamp")
        sample=(work/'frame.png').read_bytes()
        if len(configs)>1:
            canvas=Image.new('RGB',(1920,584*((len(configs)+1)//2)),'#101820')
            font=ImageFont.truetype(captions.FONTS['bold'],22)
        for i,(name,config) in enumerate(configs):
            # With no supplied copy, label the theme without inventing an instruction.
            value=content or {'heading':name.title()}
            rows=[{'caption':value}]
            cap=SimpleNamespace()
            captions.configure(cap,dict(config.options(),captions=True,steps=rows))
            align='center' if cap.caption_align=='auto' else cap.caption_align
            if cap.caption_sequence:
                cap.caption_sequence.active=[True]*total
            image=captions.subtitle(step,total,value,1,[sample],cap.caption_transparency,
                sequence=cap.caption_sequence,align=align,caption_font=cap.caption_font,
                badge=cap.badge_color,text_transparency=cap.caption_text_transparency)
            cmd=['ffmpeg','-v','error','-filter_complex_threads','2','-i','frame.png']
            filters=captions.overlay(cmd,'[0:v]format=yuv420p',work,step,image,1,align=align,
                caption_transparency=cap.caption_transparency,caption_blur=cap.caption_effects['caption_blur'])
            subprocess.run([*cmd,'-filter_complex',filters,'-frames:v','1',f'{i}.png'],
                           cwd=tmp,check=True,env=env)
            with Image.open(work/f'{i}.png') as frame:
                if len(configs)==1:
                    canvas=frame.copy()
                else:
                    x,y=(i%2)*960,(i//2)*584
                    ImageDraw.Draw(canvas).text((x+20,y+9),name,font=font,fill='white')
                    canvas.paste(frame.resize((960,540),Image.Resampling.LANCZOS),(x,y+44))
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:
            canvas.save(f,'PNG')
    return path
