"""Caption content shared by recording, timing, grounding and rendering."""


def parts(value):
    if isinstance(value, str):
        if '\n' in value or '\r' in value:
            raise ValueError('Use a single-line caption')
        return '', value
    if (not isinstance(value, dict) or value.keys() - {'heading', 'text'}
            or not all(isinstance(s, str) for s in value.values())):
        raise ValueError('Use a caption string or an object with heading and/or text strings')
    heading, text = (' '.join(value.get(key, '').split()) for key in ('heading', 'text'))
    if not heading and not text:
        raise ValueError('Provide a caption heading or text')
    return heading, text


def plain(value):
    return ' — '.join(filter(None, parts(value)))
