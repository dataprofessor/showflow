"""Single-output recording with presentation defaults."""
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from .api import Browser, Camera, Caption, Cursor
from .session import Recorder


def presets():
    auto = Caption(enabled=True, position="auto", opacity=.75)
    return {
        "tutorial": dict(captions=auto, pace="guided"),
        "product": dict(browser_padding="6%", background="aurora", cursor=Cursor(speed=.65)),
        "developer": dict(camera=Camera(max_zoom=1.2), pace="guided", theme="dark"),
        "social": dict(captions=auto, pace="brisk", cursor=Cursor(speed=.85)),
        "minimal": dict(camera=Camera(mode="off")),
        "dataprofessor": dict(theme="dark", captions=replace(auto, badge_color="#3A8EEE"),
                              browser_padding="6%", background="aurora"),
    }


@contextmanager
def record(output, *, preset="tutorial", project=None, theme=None, narration=None,
           config=None, narration_first=False, subtitles=(), sync=None,
           quality="balanced", provenance=False, authenticity="strict", dry_run=False,
           rehearsal=False, quality_check=None, **options):
    """Record browser scenes and export once, after the block succeeds."""
    if config is not None:
        from .series import load
        defaults, voice = load(config)
        options = {**defaults, **options}
        if narration is None:
            narration = voice
    if narration is None:
        narration = False
    path = Path(output).expanduser().resolve()
    if path.suffix.lower() != ".mp4":
        raise ValueError("Choose an MP4 output")
    if rehearsal and (dry_run or authenticity != "strict" or options.get("page") is not None):
        raise ValueError("Use rehearsal with a fresh strict browser capture")
    if rehearsal:
        options["isolated"] = True
    if dry_run:
        from .planning import Rehearsal, preflight
        if options.keys()-{"resolution","fps"} or narration or authenticity!="strict" or preset not in presets():
            raise ValueError("Dry runs support strict browser plans with resolution and fps only")
        draft = Rehearsal(options)
        yield draft
        draft.report = preflight(draft.plan)
        return
    if path.exists() or (provenance and path.with_suffix(".provenance.json").exists()):
        raise FileExistsError("Choose unused output paths")
    styles = presets()
    if preset not in styles:
        raise ValueError("Choose a preset from " + ", ".join(styles))
    settings = styles[preset]
    default_theme = settings.pop("theme", "light")
    settings.update(options)
    if "background" in options or "background_image" in options:
        settings.setdefault("browser_padding", "6%")
    browser = settings.pop("browser", Browser(name="none", theme=default_theme))
    if theme is not None:
        browser = replace(browser, theme=theme)
    settings.setdefault("qa", True)
    if narration_first or settings.get('word_timing'):
        settings['narration']=narration
        if sync is not None:
            settings['sync']=sync
    rec = Recorder(project or path.with_suffix(""), browser=browser, provenance=provenance,
                   authenticity=authenticity, quality_check=quality_check, **settings)
    rec.auto_labels = rec.plan["captions"] or bool(narration)
    rec.auto_voice = bool(narration)
    if rehearsal:
        from .planning import CheckedPlan
        draft = CheckedPlan(rec)
        yield draft
        draft.run()
    else:
        with rec:
            yield rec
    if rec.desktop:
        if narration or subtitles or sync not in (None,"scene"):
            raise ValueError("Use Caption.apply for timed desktop captions and subtitles")
        rec.export(path)
    else:
        rec.export(path, quality=quality, narration=narration, subtitles=subtitles, sync=sync or rec.export_defaults.get("sync","scene"))
