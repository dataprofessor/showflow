"""Shared defaults for Python, recording plans and offline exports."""
THEMES = {
    "classic": {"style": "compact"},
    "dataprofessor": {"style": "lower-third"},
    "minimal": {"style": "lower-third", "background": "#161B22", "radius": 10,
                "show_step": False, "progress": "none", "shadow": .15},
    "light": {"style": "lower-third", "background": "#FAFCFF",
              "accent": "#1555B6", "shadow": .2},
    "cinematic": {"style": "lower-third", "background": "#080B14", "radius": 8,
                  "text_align": "center", "show_step": False, "progress": "none",
                  "width": "78%", "gradient": True},
    "developer": {"style": "lower-third", "background": "#111827", "font": "mono",
                  "accent": "#85C5FF", "radius": 12, "progress": "bar"},
}


def theme(name):
    if not isinstance(name, str) or name not in THEMES:
        raise ValueError("Choose a caption theme from " + ", ".join(THEMES))
    return THEMES[name]


def themed(plan):
    if not plan.get('caption_theme'):
        return plan
    values = theme(plan['caption_theme']).copy()
    style = values.pop('style')
    font = values.pop('font', 'inter')
    return {'caption_font': font, 'caption_style': style, **plan,
            'caption_design': {**values, **plan.get('caption_design', {})}}
