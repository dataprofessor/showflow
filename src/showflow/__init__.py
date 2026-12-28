"""Record once, narrate and export many times."""
from .backends import capabilities
from .desktop import record_desktop, mac_windows, prepare_playback
from .agent_cursor import replace_agent_cursor
from .interchange import export_hyperframes
from .privacy import Privacy, redact_video
try:
    from .api import Audio, Browser, Camera, Caption, Cursor, Narration, Project, export
    from .session import Recorder
    from .teaching import Teaching
    from .playwright_record import record_page, async_record_page
    from .workflow import Agent
    from .agent_browser import AgentBrowser, AuthenticationRequired
    from .browser_tools import BrowserWorker, BrowserAdapter, benchmark_browser
    from .browser_safety import ShowflowSafetyError
    from .profiles import ProfileError
    from .planning import preflight
except ImportError as exc:
    # Allow the diagnostic CLI to run even if a recording dependency is broken.
    if (exc.name or "").split(".")[0] not in {"PIL", "playwright", "greenlet", "pyee"}:
        raise
    _dependency_error = exc

    def __getattr__(name):
        if name in {"Audio", "Browser", "Camera", "Caption", "Cursor", "Narration",
                    "AgentBrowser", "AuthenticationRequired", "ProfileError", "ShowflowSafetyError",
                    "Project", "export", "Recorder", "record_page", "async_record_page", "Agent",
                    "record", "preflight", "Teaching", "CaptureError"}:
            raise ImportError("Recording dependency unavailable. Run showflow doctor.") from _dependency_error
        raise AttributeError(name)

# Preserve existing imports of showflow.record and its CLI helpers.
if "Recorder" in globals():
    from types import ModuleType
    from .quick import record as _record
    from .evidence import CaptureError

    class _RecordingModule(ModuleType):
        __call__ = staticmethod(_record)

    record.__class__ = _RecordingModule
