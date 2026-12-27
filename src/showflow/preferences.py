"""Shared CLI and plan settings for browser appearance and render folders."""
from pathlib import Path
if __package__:
    from .captions import DEFAULT_ALIGN, DEFAULT_TRANSPARENCY
else:
    from captions import DEFAULT_ALIGN, DEFAULT_TRANSPARENCY

THEMES = ('light', 'dark', 'system')


STYLES = {'dataprofessor': dict(resolution='4k', fps=60, browser_frame='chrome',
    os='mac', theme='dark', cursor_speed=.5, browser_padding='6%', captions=True,
    qa=True, caption_align=DEFAULT_ALIGN, caption_font='inter', caption_transparency=DEFAULT_TRANSPARENCY, caption_text_transparency=.12, caption_blur=2.5, caption_fade=.18,
    badge_color='#3A8EEE', camera='smart')}


def apply_preset(plan):
    name=plan.get('preset')
    if name is None:
        return plan
    if name not in STYLES:
        raise ValueError('Unknown recording preset')
    defaults=STYLES[name].copy()
    if plan.get('caption_theme'):
        defaults.pop('caption_font')
        if plan.get('caption_theme')!='classic':
            defaults.pop('caption_transparency')
            defaults.pop('caption_text_transparency')
    if plan.get('caption_style')=='lower-third':
        defaults.pop('caption_transparency')
        defaults.pop('caption_text_transparency')
    return {**defaults, **plan}


def page_zoom(value):
    return "auto" if value == "auto" else zoom_factor(value)


def zoom_factor(value):
    """Accept factors (1.25), percentages (125) and strings ('125%')."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError('Zoom must be a number or percentage')
    s = str(value).strip()
    number = float(s.removesuffix('%'))
    factor = number / 100 if s.endswith('%') or number >= 25 else number
    if not 0.25 <= factor <= 3:
        raise ValueError('Zoom range is 25% to 300%')
    return factor


CHROME_SCALES=(1.0,1.25,1.5)
DEFAULT_CHROME_SCALE=1.5


def chrome_flag(parser):
    parser.add_argument('--chrome-ui-scale',type=float,choices=CHROME_SCALES,
                        help='Chrome controls only, default 1.5')


def appearance_flags(parser):
    chrome_flag(parser)
    if __package__:
        from .captions import add_caption_flags
        from .layout import add_layout_flags
    else:
        from captions import add_caption_flags
        from layout import add_layout_flags
    add_caption_flags(parser)
    add_layout_flags(parser)
    parser.add_argument('--cursor-style', choices=('auto','mac','ubuntu'))
    parser.add_argument('--scroll-style', choices=('trackpad','smooth','wheel'))
    parser.add_argument('--typing-speed', type=float, help='Words per minute')
    parser.add_argument('--project', action='store_true', default=None,
                        help='Keep editable frames and an offline export timeline')
    parser.add_argument('--os', '--browser-os', dest='os', choices=('mac', 'ubuntu'),
                        help='Visual browser frame OS (default mac)')
    parser.add_argument('--theme', '--color-scheme', choices=THEMES,
                        help='Page and toolbar color preference (default system)')
    parser.add_argument('--zoom', type=page_zoom,
                        help='Page-only zoom, for example auto, 125%%, 125 or 1.25')


def project_output(requested, name, root=Path('renders')):
    """Keep explicit MP4 paths compatible. Allocate a new folder for each named run."""
    if requested is not None and requested.suffix.lower()=='.mp4':
        requested.parent.mkdir(parents=True,exist_ok=True)
        return requested
    folder = requested if requested is not None else root / name
    if folder.name in ('', '.', '..'):
        raise ValueError('Give the project folder a name')
    candidate = folder
    number = 1
    while True:
        try:
            candidate.mkdir(parents=True,exist_ok=False)
            return candidate / (folder.name+'.mp4')
        except FileExistsError:
            number += 1
            candidate = folder.with_name(f'{folder.name}-{number:02d}')


def load_profile(path=None):
    import json
    if __package__:
        from .pacing import PACES
    else:
        from pacing import PACES
    defaults=json.loads(Path(__file__).with_name('recorder-profile.json').read_text())
    config=json.loads(Path(path).read_text()) if path else {}
    if config.keys()-defaults.keys():
        raise ValueError('Unknown profile setting')
    options={**defaults['recording'],**config.pop('recording',{})}
    allowed=set(STYLES['dataprofessor'])|{'caption_theme','caption_style','caption_design','keyboard_volume','pace','workers','render_profile','app_zoom','zoom','caption_position','background','background_theme','chrome_ui_scale'}
    if options.keys()-allowed or options['pace'] not in PACES:
        raise ValueError('Invalid recording preferences')
    result={**defaults,**config,'recording':options}
    if not all(type(v)==bool for v in (options['qa'],options['captions'],result['auto_correct'])):
        raise ValueError('Use JSON booleans for QA, captions and auto_correct')
    if __package__:
        from .continuity import DETAILS
    else:
        from continuity import DETAILS
    if result['instructional_detail'] not in DETAILS:
        raise ValueError('Invalid instructional_detail')
    return result
