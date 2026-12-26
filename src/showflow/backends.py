"""Host discovery. No permission requests or desktop processes during inspection."""
import ctypes
from ctypes.util import find_library
from importlib.util import find_spec
import os
from pathlib import Path
import platform
import plistlib
import shutil
import sys
import subprocess


def host():
    return {"darwin": "macos", "win32": "windows", "linux": "linux"}.get(sys.platform, "other")


def resolve_backend(backend):
    default = {"macos": "screencapturekit", "windows": "windows", "linux": "x11"}.get(host(), "browser")
    if backend == "auto":
        return default
    if backend not in ("x11", "screencapturekit", "windows", "browser"):
        raise ValueError("Choose backend='auto', 'browser', 'x11', 'screencapturekit' or 'windows'")
    if backend not in (default, "browser"):
        raise ValueError(f"Backend {backend!r} is unavailable on {host()}. Use backend='auto'.")
    return backend


def editor_path():
    override = os.getenv("VSCODE_DESKTOP")
    if override:
        candidates = [Path(override).expanduser()]
    elif host() == "macos":
        candidates = [root / "Visual Studio Code.app"
                      for root in (Path("/Applications"), Path.home() / "Applications")]
    elif host() == "windows":
        candidates = [Path(os.environ[key]) / subdir / "Microsoft VS Code/Code.exe"
                      for key, subdir in (("LOCALAPPDATA", "Programs"), ("ProgramFiles", ""),
                                          ("ProgramFiles(x86)", "")) if os.getenv(key)]
    else:
        from .desktop import TOOLS
        candidates = [TOOLS / "vscode-desktop/code"]
        if path := shutil.which("code"):
            candidates.append(Path(path).resolve())
    for path in candidates:
        if host() == "macos" and path.suffix == ".app":
            contents = path / "Contents"
            try:
                with (contents / "Info.plist").open("rb") as plist:
                    binary = plistlib.load(plist)["CFBundleExecutable"]
                if not isinstance(binary, str) or not binary or Path(binary).name != binary:
                    continue
                path = contents / "MacOS" / binary
            except (OSError, KeyError, plistlib.InvalidFileException):
                continue
        if path.parent.name == "bin" and (path.parents[1] / "code").is_file():
            path = path.parents[1] / "code"
        if path.is_file() and os.access(path, os.X_OK):
            return str(path.resolve())
    return None


def _screen_permission():
    try:
        core = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        probe = core.CGPreflightScreenCaptureAccess
        probe.argtypes = []
        probe.restype = ctypes.c_bool
        return bool(probe())
    except (AttributeError, OSError):
        return None


def apple_tools():
    if not shutil.which("xcrun"):
        return False
    try:
        for args in (["xcode-select", "-p"], ["xcrun", "--find", "swift"]):
            if subprocess.run(args, capture_output=True, timeout=5).returncode:
                return False
    except (OSError, subprocess.TimeoutExpired):
        return False
    return True


def capabilities():
    """Return JSON-friendly prerequisite estimates. Run doctor for a live browser probe."""
    system = host()
    backend = resolve_backend("auto")
    reasons = {}
    browser = all(find_spec(name) is not None for name in ("playwright", "PIL")) and all(
        shutil.which(name) for name in ("ffmpeg", "ffprobe"))
    if not browser:
        reasons["browser"] = "Install Playwright, Pillow, FFmpeg and FFprobe, then run showflow doctor."
    code = editor_path()
    if not code:
        reasons["editor"] = "Install desktop VS Code or set VSCODE_DESKTOP to its executable."
    permission = None
    editor = bool(code and browser)
    terminal = full_display = False
    if system == "linux":
        from .desktop import TOOLS
        screen = os.getenv("XVFB") or (TOOLS / "screen/usr/bin/Xvfb")
        xvfb = os.access(screen, os.X_OK) if os.getenv("XVFB") or Path(screen).exists() else shutil.which("Xvfb")
        display = bool(xvfb and shutil.which("xauth") and shutil.which("xkbcomp") and
                       find_library("Xtst") and find_library("X11"))
        full_display = bool(shutil.which("ffmpeg") and find_library("X11"))
        if not display:
            reasons["display"] = "Install Xvfb, xauth, xkbcomp, libX11 and libXtst on Linux."
        editor = editor and display
        if display and browser and Path("/usr/bin/python3").is_file():
            try:
                terminal = subprocess.run(
                    ["/usr/bin/python3", "-I", "-c",
                     "import gi,cairo; gi.require_version('Vte','2.91'); from gi.repository import Vte,Gtk"],
                    capture_output=True, timeout=5).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                pass
        if not terminal:
            reasons["terminal"] = "Check X11 tools, system Python, GTK 3 and VTE 2.91."
    elif system == "macos":
        permission = _screen_permission()
        major = int(platform.mac_ver()[0].split(".")[0] or 0)
        full_display = bool(major >= 15 and permission and apple_tools())
        editor = editor and full_display
        if not full_display:
            reasons["display"] = ("Desktop capture needs macOS 15+, Xcode Command Line Tools and "
                                  "Screen Recording permission for the launching app.")
        terminal = browser and full_display
        if not terminal:
            reasons["terminal"] = ("Apple Terminal needs macOS 15+, Xcode Command Line Tools and "
                                   "Screen Recording permission for the launching app.")
    elif system == "windows":
        reasons["terminal"] = "Standalone terminal capture needs macOS or Linux."
    else:
        editor = False
        reasons["desktop"] = "This platform supports browser workflows only."
    return dict(platform=system, backend=backend, browser=browser, editor=editor, terminal=terminal,
                full_display=full_display, multi_window=browser, side_by_side=editor, screen_recording_permission=permission,
                reasons=reasons)
