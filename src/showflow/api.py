"""Public API for editable projects, voice auditions and offline re-export."""
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import tempfile
import wave

from . import credentials as secrets, narration as speech, stock_voice, keysound
from .export import export as render_project
from .captions import DEFAULT_ALIGN, DEFAULT_TRANSPARENCY, transparency as _fraction


@dataclass(frozen=True)
class Browser:
    name: str = 'chrome'
    os: str = 'macos'
    theme: str = 'light'
    zoom: float | str = 1.0


@dataclass(frozen=True)
class Cursor:
    style: str = 'auto'
    speed: float = .5
    movement: str = 'natural'
    hide_embedded: tuple[str, ...] = ()
    auto_replace: bool = True


@dataclass(frozen=True)
class Camera:
    mode: str = 'smart'
    max_zoom: float = 1.4
    smooth: bool = True


@dataclass(frozen=True)
class Caption:
    enabled: bool = False
    position: str = DEFAULT_ALIGN
    transparency: float | str | None = None
    font: str | None = None
    badge_color: str = '#308AFF'
    opacity: float | str | None = None

    style: str | None = None
    text_align: str | None = None
    background: str | None = None
    accent: str | None = None
    heading_color: str | None = None
    text_color: str | None = None
    progress: str | None = None
    show_step: bool | None = None
    padding: int | None = None
    radius: int | None = None
    blur: float | None = None
    shadow: float | None = None
    width: str | float | None = None
    rise: bool | None = None

    theme: str | None = None
    gradient: bool | None = None
    avoid_obstruction: bool = True

    def __post_init__(self):
        from .themes import theme
        values = dict(style="compact", font="Inter", text_align="left", background="#091D24",
                      accent="#92F5DD", progress="segments", show_step=True, padding=28,
                      radius=20, shadow=.32, width="auto", rise=False, gradient=False)
        if self.theme is not None:
            values.update(theme(self.theme))
        for key, value in values.items():
            if getattr(self, key) is None:
                object.__setattr__(self, key, value)
        if not isinstance(self.avoid_obstruction,bool):
            raise ValueError("Use a boolean for avoid_obstruction")
        if self.transparency is None:
            object.__setattr__(self, 'transparency', DEFAULT_TRANSPARENCY)

    def options(self):
        from .captions import design
        from .lower_third import Design
        settings = {key:getattr(self,key) for key in Design.__dataclass_fields__}
        design(self.style, settings)
        options = dict(captions=self.enabled,caption_align="bottom-center" if self.position=="auto" and not self.avoid_obstruction else self.position,caption_font=self.font.lower(),
                    caption_transparency=self.transparency if self.opacity is None else 1-_fraction(self.opacity),
                    badge_color=self.badge_color,caption_style=self.style)
        if self.style == 'lower-third':
            options['caption_design'] = settings
        if self.blur is not None:
            options['caption_blur'] = self.blur
        return options

    def preview(self, source, *, at, output, heading="", text="", step=1, total=1):
        """Render a single captured frame with this caption."""
        from .caption_preview import render
        return render(source, at, output, [(self.theme or self.style,self)], heading, text, step, total)

    def compare(self, source, *, themes, output, at=0, heading="", text="", step=1, total=1):
        """Compare named themes on the same frame."""
        from .caption_preview import render
        configs = [(name,Caption(enabled=True,theme=name,position=self.position)) for name in themes]
        return render(source, at, output, configs, heading, text, step, total)

    def apply(self, source, output, steps, *, resolution='1080p', fps=30,
              timing="manual", evidence=None, subtitles=()):
        """Caption an existing desktop MP4 using start times in seconds."""
        from .timed_captions import apply
        return apply(self, source, output, steps, resolution, fps, timing, evidence, subtitles)


@dataclass(frozen=True)
class Audio:
    keyboard: bool = True
    keyboard_volume: float = .65
    clicks: bool = False


@dataclass(frozen=True)
class Narration:
    provider: str = 'kokoro'
    voice: str | None = None
    model: str | Path | None = None
    speed: float = 1.0
    volume: float = 1.0
    cache: bool = True
    persistent: bool = False
    credentials: Path | None = None
    pronunciation: dict[str,str] = field(default_factory=dict)
    script: Path | None = None

    def __post_init__(self):
        if not isinstance(self.cache,bool) or not isinstance(self.persistent,bool):
            raise ValueError('Use booleans for cache and persistent')
        if self.provider not in speech.PROVIDERS:
            raise ValueError('Unknown narration provider')
        if not .5<=self.speed<=2 or not 0<=self.volume<=1:
            raise ValueError('Choose speed 0.5–2 and volume 0–1')
        if self.provider=='piper' and (not self.model or self.voice):
            raise ValueError('Provide a Piper ONNX model instead of a voice ID')
        if self.provider=='kokoro' and self.voice is None:
            object.__setattr__(self,'voice',stock_voice.DEFAULT)
        if self.provider=='kokoro' and self.model:
            raise ValueError('Kokoro uses its stock model')
        if self.persistent and (not self.cache or self.provider not in (*secrets.KEYS,"kokoro")):
            raise ValueError('Persistent caching requires Kokoro or a hosted provider and cache=True')
        if any(not isinstance(k,str) or not k or not isinstance(v,str) or not v.strip() for k,v in self.pronunciation.items()):
            raise ValueError('Provide nonempty pronunciation pairs')

    def _settings(self):
        return dict(tts=self.provider,voice=self.voice,tts_model=None if self.provider=='piper' else self.model,
                    credentials=self.credentials,cache=self.cache,persistent=self.persistent,
                    pronunciation=self.pronunciation)

    @classmethod
    def from_config(cls, path=None, **overrides):
        """Explicitly opt into user preferences. No project config discovery."""
        import tomllib
        source=Path(path).expanduser() if path else secrets.home()/'config.toml'
        settings=tomllib.loads(source.read_text())['tts']
        allowed={'provider','voice','speed','volume','model','cache','persistent','pronunciation'}
        if settings.keys()-allowed:
            raise ValueError('Use only speech preferences in [tts]. Keep credentials separate.')
        return cls(**{**settings,**overrides})

    def validate(self):
        """Check local assets or credential presence without billing a request."""
        if self.provider in secrets.KEYS:
            speech.hosted_voice.validate(self.provider,self.voice,self.model,self.credentials)
        elif self.provider=='kokoro':
            if (self.voice or stock_voice.DEFAULT) not in self.voices():
                raise ValueError('Unknown Kokoro voice')
        else:
            from importlib.util import find_spec
            if not Path(self.model).is_file() or not Path(str(self.model)+'.json').is_file() or not find_spec('piper'):
                raise ValueError('Install Piper and provide the model and adjacent .onnx.json file')
        return True

    @staticmethod
    def voices():
        return stock_voice.voices(stock_voice.load())

    @staticmethod
    def clear_cache():
        stock_voice._engine.cache_clear()
        folder=secrets.home()/'speech-cache'
        if folder.exists():
            secrets.check(secrets.home(),directory=True)
            secrets.check(folder,directory=True)
            for item in folder.glob('*.wav'):
                if len(item.stem)==64 and all(c in '0123456789abcdef' for c in item.stem):
                    item.unlink()

    def preview(self,text,output='preview.wav'):
        """Write a standalone WAV. A hosted preview uses the selected provider."""
        path=Path(output)
        if path.suffix.lower()!='.wav':
            raise ValueError('Preview output must be a WAV')
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            script=Path(tmp)/'script.json'
            script.write_text(json.dumps({'1':{'text':text}}))
            clips=speech.prepare(script,[{'scene':1}],1,tmp,self.model if self.provider=='piper' else None,
                                 self.speed,**self._settings())
            with wave.open(str(path),'wb') as wav:
                wav.setparams((1,2,keysound.RATE,0,'NONE',''))
                with clips[1][1].open('rb') as f:
                    while data:=f.read(65536):
                        if self.volume!=1:
                            from array import array
                            data=array('h',(round(x*self.volume) for x in array('h',data))).tobytes()
                        wav.writeframesraw(data)
        return path

    @classmethod
    def compare(cls,text,voices,output='voice-previews',**options):
        import re
        result={}
        for i,name in enumerate(voices,1):
            label=re.sub('[^a-zA-Z0-9_-]','_',name)
            result[name]=cls(voice=name,**options).preview(text,Path(output)/f'{i:02}-{label}.wav')
        return result

    def estimate(self,project,*,price_per_thousand=None):
        result=export(project,None,narration=self,preflight=True)
        if price_per_thousand is not None:
            if not math.isfinite(price_per_thousand) or price_per_thousand<0:
                raise ValueError('Invalid price')
            result['estimated_cost']=result['max_characters']*price_per_thousand/1000
        return result


@dataclass(frozen=True)
class Project:
    root: Path

    @classmethod
    def load(cls,path):
        if isinstance(path,cls):
            return path
        p=Path(path).expanduser()
        if not (p/'project.json').exists() and p.suffix!='.project':
            p=Path(str(p)+'.project')
        if not all((p/n).is_file() for n in ('project.json','timeline.json')):
            raise FileNotFoundError(f'No saved project at {p}')
        return cls(p.resolve())

    def rerecord_scene(self, number, capture, *, output, preserve_narration=True, **settings):
        """Run a callback once and splice its last scene into a new project."""
        from .session import Recorder
        from .splice import _load
        from .toolbar import HEIGHT
        info, _, _, _ = _load(self, number)
        destination = Path(output).expanduser()
        if destination.suffix != ".project":
            destination = Path(str(destination) + ".project")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        if not callable(capture) or {"authenticity", "project", "resolution", "fps"} & settings.keys():
            raise ValueError("Supply a capture callback and keep the original format")
        frame = info["frame"]
        settings.setdefault("browser", Browser(name=frame, os=info["os"]))
        settings.setdefault("cursor", Cursor(style=info["cursor"]))
        settings.setdefault("captions", info["captions"])
        if frame == "chrome":
            settings.setdefault("chrome_ui_scale", info["top"] / info["scale"] / HEIGHT[frame])
        with tempfile.TemporaryDirectory() as tmp:
            with Recorder(Path(tmp)/"take", resolution="4k" if info["scale"]==2 else "1080p",
                          fps=info["fps"], **settings) as rec:
                capture(rec)
            return self.replace_scene(number, rec.project, source_scene=len(rec.validate()["events"]),
                                      output=destination, preserve_narration=preserve_narration)

    def replace_scene(self, number, replacement, *, output, source_scene=1, preserve_narration=True):
        """Copy one freshly recorded scene into a new project without replay."""
        from .splice import replace_scene
        return replace_scene(self, number, Project.load(replacement), source_scene, output, preserve_narration)

    def export(self,output,**kwargs):
        return export(self,output,**kwargs)


def export(project,output,*,narration=False,quality='balanced',resolution='source',
           fps=None,captions=None,caption_opacity=None,preflight=False,provenance=False,
           auto_correct=False,max_retries=2,**options):
    """Re-render a capture without speech unless narration=True or a Narration is supplied."""
    root=Project.load(project).root
    info=json.loads((root/'project.json').read_text())
    if resolution=='4k':
        if info['scale']!=2:
            raise ValueError('Record in 4K to export in 4K')
        resolution='source'
    if quality=='draft':
        options['draft']=True
        quality='fast'
    if isinstance(captions,Caption):
        options.update(captions.options())
    elif captions is not None:
        options['captions']=captions
    if caption_opacity is not None:
        options['caption_transparency']=1-_fraction(caption_opacity)
    if narration is True:
        narration=Narration()
    if isinstance(narration,Narration):
        script=options.pop('voice_script',None) or narration.script or root/'narration.json'
        if not Path(script).is_file() and (narration.script or Path(script)!=root/'narration.json'):
            raise FileNotFoundError(script)
        settings=narration._settings()
        extra={key:settings.pop(key) for key in ('credentials','cache','persistent','pronunciation')}
        options.update(voice_script=script if Path(script).is_file() else None,
                       voice_model=narration.model if narration.provider=='piper' else None,
                       voice_rate=narration.speed,voice_volume=narration.volume,
                       speech_options=extra,
                       **settings)
    elif narration is False or narration is None:
        options.update(voice_volume=0)
    else:
        raise TypeError('Use a Narration instance or a boolean')
    from .evidence import audit, sidecar
    evidence = info.get("evidence")
    if evidence and evidence["authenticity"] == "strict" and not preflight:
        audit(root, info)
    if provenance and not evidence:
        raise ValueError("No capture evidence available for this project")
    result = render_project(root,Path('check.mp4') if preflight else Path(output),profile=quality,
                          resolution=resolution,output_fps=fps,preflight=preflight,auto_correct=auto_correct,
                          max_retries=max_retries,**options)
    if provenance and not preflight:
        sidecar(output, dict(evidence, narration_requested=bool(narration),
                             qa_flags=result.get("qa_flags")))
    return result
