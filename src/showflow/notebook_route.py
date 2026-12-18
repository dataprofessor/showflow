"""Open existing notebook links in Google Colab without publishing files."""
import re
from urllib.parse import urlsplit


def colab_url(value):
    url=urlsplit(value)
    if url.scheme=='https' and url.netloc=='colab.research.google.com' and url.path.startswith(('/drive/','/github/','/notebooks/','/gist/')):
        return value
    if url.scheme=='https' and url.netloc=='github.com' and re.fullmatch(r'/[\w.-]+/[\w.-]+/blob/[^/]+/.+\.ipynb',url.path,re.I):
        return 'https://colab.research.google.com/github'+url.path
    raise ValueError('Provide an accessible Colab or public GitHub notebook link. Local files are never uploaded automatically.')


def notebook_link(intent):
    for link in re.findall(r'https://[^\s]+',intent):
        try:
            return colab_url(link.rstrip('.,;)'))
        except ValueError:
            continue
    return None
