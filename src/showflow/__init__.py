"""Record once, narrate and export many times."""
from .desktop import record_desktop
try:
    from .api import Audio, Browser, Camera, Caption, Cursor, Narration, Project, export
    from .session import Recorder
    from .playwright_record import record_page, async_record_page
    from .workflow import Agent
except ImportError as exc:
    # Allow the diagnostic CLI to run even if a recording dependency is broken.
    if (exc.name or "").split(".")[0] not in {"PIL", "playwright", "greenlet", "pyee"}:
        raise
    _dependency_error = exc

    def __getattr__(name):
        if name in {"Audio", "Browser", "Camera", "Caption", "Cursor", "Narration",
                    "Project", "export", "Recorder", "record_page", "async_record_page", "Agent"}:
            raise ImportError("Recording dependency unavailable. Run showflow doctor.") from _dependency_error
        raise AttributeError(name)
