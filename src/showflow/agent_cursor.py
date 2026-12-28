"""Recover a moving blue agent pointer from two aligned recordings."""
from contextlib import contextmanager
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import tempfile

from .credentials import child_env


def _probe(path):
    from .review import timing_gaps
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)
    ], env=child_env()))
    v, = [s for s in data["streams"] if s["codec_type"] == "video"]
    rate = Fraction(v["avg_frame_rate"])
    if (rate <= 0 or rate > 120 or v["width"] % 2 or v["height"] % 2
            or abs(float(v.get("start_time", 0))) > .001 or timing_gaps(path, float(rate))
            or v.get("color_transfer") in ("smpte2084", "arib-std-b67")
            or any(int(i.get("rotation", 0)) for i in v.get("side_data_list", []))):
        raise ValueError("Use an unrotated, even-sized SDR master starting at zero with constant frame rate")
    return v["width"], v["height"], rate


@contextmanager
def _frames(path):
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", str(path),
           "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, env=child_env()) as proc:
        try:
            yield proc.stdout
        finally:
            if proc.poll() is None and not proc.stdout.closed:
                proc.stdout.close()
        if proc.wait():
            raise ValueError("Video decode failed")


def _hotspot(image, clean):
    """Locate an isolated blue disk or arrow core, with a softer blue halo."""
    import numpy as np
    # Find the changed area before measuring its shape at full resolution.
    step = 3
    delta = image[::step, ::step].astype('int16') - clean[::step, ::step]
    y, x = np.where((delta[:,:,2] - delta[:,:,0] > 48) & (image[::step, ::step, 2] > 145))
    if not len(x):
        if np.abs(delta).max() > 55:
            raise ValueError("Unrecognized difference between source frames")
        return None
    left, top = max(0, int(x.min())*step-32), max(0, int(y.min())*step-32)
    right, bottom = int(x.max())*step+33, int(y.max())*step+33
    if right-left > 220 or bottom-top > 220:
        raise ValueError("Multiple overlays or misaligned frames")
    delta[top//step:bottom//step+1, left//step:right//step+1] = 0
    if np.abs(delta).max() > 55:
        raise ValueError("Changes outside the cursor area")
    crop = image[top:bottom,left:right].astype('int16')
    diff = crop-clean[top:bottom,left:right]
    blue = diff[:,:,2] - diff[:,:,0]
    core = ((blue > 72) & (crop[:,:,2] > 155) &
            (crop[:,:,2]-crop[:,:,1] > 22) & (crop[:,:,2]-crop[:,:,0] > 65))
    yy, xx = np.where(core)
    if len(xx) < 12:
        raise ValueError("Uncertain cursor core")
    w,h = int(np.ptp(xx))+1, int(np.ptp(yy))+1
    if not (5 <= w <= 84 and 5 <= h <= 96 and .45 < w/h < 1.6):
        raise ValueError("Unsupported cursor shape")
    halo = (blue > 14) & (blue <= 72)
    if halo.sum() < max(10, len(xx)*.09):
        raise ValueError("No recognizable blue glow")
    # Round spots click at their center. Arrow tips point to the upper left.
    if .82 <= w/h <= 1.2 and .57 <= len(xx)/(w*h) <= .91:
        x0, y0 = round(xx.mean()), round(yy.mean())
    elif len(xx)/(w*h) < .72 and abs(xx.min()-xx[yy.argmin()]) < w*.35:
        x0, y0 = int(xx[yy.argmin()]), int(yy.min())
    else:
        raise ValueError("Ambiguous cursor hotspot")
    return (left+x0, top+y0), (left, top, min(right, image.shape[1]), min(bottom, image.shape[0]))


def replace_agent_cursor(source, output, *, clean=None, scale=1):
    """Replace a blue glowing pointer using a synchronous cursor-free MP4 as evidence."""
    import numpy as np
    from PIL import Image
    from playwright.sync_api import sync_playwright
    from .browser_runtime import launch_checked
    from .pipeline import sprites
    from .record import POINTER

    src = Path(source).resolve(strict=True)
    base = Path(clean).resolve(strict=True) if clean else src.with_suffix(".clean.mp4")
    dest = Path(output).absolute()
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    if dest.suffix.lower() != ".mp4" or scale not in (1,2):
        raise ValueError("Choose a new MP4 and scale 1 or 2")
    if not src.is_file() or not base.is_file():
        raise ValueError("Provide an aligned cursor-free master via clean= or a sibling .clean.mp4")
    width,height,rate = _probe(src)
    if _probe(base) != (width,height,rate):
        raise ValueError("Video size and timing must match")
    size = width*height*3
    path = []
    with _frames(src) as raw, _frames(base) as plates:
        while True:
            a,b = raw.read(size), plates.read(size)
            if not a and not b:
                break
            if len(a) != size or len(b) != size:
                raise ValueError("Frame counts must match")
            try:
                path.append(_hotspot(np.frombuffer(a,'uint8').reshape(height,width,3),
                                     np.frombuffer(b,'uint8').reshape(height,width,3)))
            except ValueError as exc:
                raise ValueError(f"Frame {len(path)} cannot be repaired safely. {exc}") from exc
    points = [p[0] for p in path if p is not None]
    if len(set(points)) < 3 or not any(abs(x-points[0][0])+abs(y-points[0][1]) > 12 for x,y in points):
        raise ValueError("No moving blue cursor verified")
    with sync_playwright() as pw:
        browser, _ = launch_checked(pw)
        try:
            arrow = sprites(browser, POINTER, scale, "mac")["arrow"]
        finally:
            browser.close()
    sprite = Image.frombytes("RGBA",(144,144),arrow)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp)/"out.mp4"
        cmd = ["ffmpeg","-v","error","-f","rawvideo","-pixel_format","rgb24","-video_size",
               f"{width}x{height}","-framerate",str(rate),"-i","-","-i",str(src),
               "-map","0:v:0","-map","1:a?","-c:a","copy","-c:v","libx264","-threads","4",
               "-crf","14","-pix_fmt","yuv420p","-movflags","+faststart",str(target)]
        with _frames(src) as original, _frames(base) as plates, subprocess.Popen(
                cmd,stdin=subprocess.PIPE,env=child_env()) as enc:
            for sample in path:
                data, plate = original.read(size), plates.read(size)
                if len(data) != size or len(plate) != size:
                    raise ValueError("Input changed during export")
                if sample:
                    point, box = sample
                    frame = Image.frombytes("RGB",(width,height),data)
                    frame.paste(Image.frombytes("RGB",(width,height),plate).crop(box),box)
                    frame.paste(sprite,(point[0]-60,point[1]-60),sprite)
                    data = frame.tobytes()
                enc.stdin.write(data)
            enc.stdin.close()
            if original.read(1) or plates.read(1) or enc.wait():
                raise ValueError("Cursor export failed")
        dest.hardlink_to(target)
    return {"frames": len(path), "replaced": len(points)}
