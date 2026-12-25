"""User-owned media stays outside the installed distribution and projects."""
import os
from pathlib import Path


def asset_dir():
    override = os.environ.get('SHOWFLOW_ASSET_DIR')
    if override:
        return Path(override).expanduser().resolve()
    return Path.home() / '.config' / 'showflow' / 'assets'
