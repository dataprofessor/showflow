"""Use the shared caption compositor on a flat desktop capture."""
import json
import math
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace

from . import captions, lesson
from .caption_content import plain
from .credentials import child_env
from .privacy import clean


def apply(config, source, output, steps, resolution, fps, timing, evidence, subtitles):
    source, output = Path(source).resolve(strict=True), Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    if not config.enabled or not steps or output.suffix.lower() != '.mp4':
        raise ValueError('Enable captions, provide timed steps and choose an MP4 output')
    if resolution not in ('720p','1080p','4k') or fps not in (30,60):
        raise ValueError('Choose 720p, 1080p or 4k at 30 or 60 fps')
    env = child_env()
    probe = subprocess.check_output([
        'ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=duration',
        '-of','json',str(source)],env=env)
    duration = float(json.loads(probe)['streams'][0]['duration'])
    rows = clean(list(steps))
    if not rows or not all(isinstance(row,dict) for row in rows):
        raise ValueError('Provide timed caption objects')
    subtitles=lesson.formats(subtitles)
    lesson.check_tracks(output,subtitles)
    report=output.with_suffix('.timing.json')
    if timing=='auto':
        if report.exists():
            raise FileExistsError(report)
        rows,method=lesson.automatic(source,rows,duration,evidence)
    elif timing!='manual' or evidence is not None:
        raise ValueError("Use manual or auto timing. Evidence requires auto timing")
    previous = -1
    for row in rows:
        start = row.get('start')
        if (type(start) not in (int,float) or not 0 <= start < duration
                or not previous < math.ceil(start*fps) < math.ceil(duration*fps) or not plain(row.get('caption','')).strip()
                or row.keys()-{'start','caption'}):
            raise ValueError('Use increasing start times within the recording and nonempty captions')
        previous = math.ceil(start*fps)
    cap = SimpleNamespace()
    captions.configure(cap,dict(steps=rows,**config.options()))
    k = 2 if resolution=='4k' else 1
    w,h = 1920*k,1080*k
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        cmd = ['ffmpeg','-v','error','-n','-filter_complex_threads','2','-i',str(source)]
        filters = (f'[0:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease:'
                   f'force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:0x101820,setsar=1')
        align = 'center' if cap.caption_align=='auto' else cap.caption_align
        for i,row in enumerate(rows,1):
            start = row['start']
            end = rows[i]['start'] if i<len(rows) else duration
            sample = subprocess.check_output([
                'ffmpeg','-v','error','-ss',str(start),'-i',str(source),'-frames:v','1',
                '-vf','scale=480:-2','-f','image2pipe','-c:v','png','-'],env=env)
            if not sample:
                raise ValueError('No video frame at caption start')
            image = captions.subtitle(i,len(rows),row['caption'],k,[sample],cap.caption_transparency,
                                      align=align,caption_font=cap.caption_font,sequence=cap.caption_sequence,
                                      badge=cap.badge_color,text_transparency=cap.caption_text_transparency)
            filters = captions.overlay(cmd,filters,work,i,image,k,(start,end),fps=fps,total=len(rows),
                                       align=align,caption_transparency=cap.caption_transparency,**cap.caption_effects)
        if resolution=='720p':
            filters += ',scale=1280:720'
        output.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run([*cmd,'-filter_complex',filters+'[out]','-map','[out]','-map','0:a?',
                        '-c:a','copy','-c:v','libx264','-threads','3','-pix_fmt','yuv420p',
                        '-crf','16','-preset','veryfast','-movflags','faststart',str(output)],
                       cwd=tmp,env=env,check=True)
    clock=[]
    for i,row in enumerate(rows):
        start=math.ceil(row['start']*fps-1e-6)/fps
        end=math.ceil(rows[i+1]['start']*fps-1e-6)/fps if i+1<len(rows) else duration
        notes=list(lesson.issues(row,end-start))
        if cap.caption_sequence:
            notes.extend(cap.caption_sequence.diagnostics[i+1]['issues'])
        clock.append(dict(start=start,end=end,issues=notes))
    if timing=='auto':
        report.write_text(json.dumps(dict(method=method,scene_timing=clock),indent=2))
    lesson.write_tracks(output,subtitles,rows,clock)
    return output
