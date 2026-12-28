"""Validate both distributions before granting a job publishing credentials."""
from hashlib import sha256
from pathlib import Path
import re
import tarfile
import tomllib
import zipfile

project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
version = project["version"]
if not re.fullmatch(r"0\.1\.(0|[1-9][0-9]*)", version):
    raise SystemExit("Only 0.1.x releases are enabled")
prefix = f"showflow-{version}"
wheel = Path("dist", f"{prefix}-py3-none-any.whl")
source = Path("dist", f"{prefix}.tar.gz")
if set(Path("dist").iterdir()) != {wheel, source}:
    raise SystemExit("Unexpected distribution files")

with zipfile.ZipFile(wheel) as whl, tarfile.open(source) as sdist:
    expected_files = {"showflow/" + name for name in (
        "browser_tools.py", "browser_vision.py", "browser_login.py", "agent_browser.py", "browser_cli.py", "profiles.py", "browser_safety.py", "agent_cursor.py", "interchange.py", "integrated.py", "consistency.py", "spectrum.json", "lesson.py", "timed_captions.py", "lower_third.py", "themes.py", "caption_preview.py", "series.py", "caption_content.py", "page_fit.py", "quick.py", "planning.py", "observation.py", "local_mcp.py", "evidence.py", "privacy.py", "splice.py", "studio.py", "_apple_terminal.py", "terminal.swift", "_stage.py", "_terminal_window.py", "teaching.py", "word_timing.py", "voice_plan.py", "_terminal_frames.py", "terminal_lesson.py", "cli.py", "cursor.js", "pointer_guard.js", "editor.html",
        "toolbar.html", "recorder-profile.json", "examples/csv/scenes.json",
    )}
    for path in Path("src/showflow/skills").rglob("*.md"):
        expected_files.add(path.relative_to("src").as_posix())
        if f"{prefix}/{path.as_posix()}" not in sdist.getnames():
            raise SystemExit(f"Missing skill resource: {path}")
    expected_files.update({"showflow/skill.py", "showflow/skills/showflow-record/SKILL.md", "showflow/continuity.py"})
    missing = expected_files.difference(whl.namelist())
    if missing:
        raise SystemExit(f"Missing runtime files: {sorted(missing)}")
    if any(name.startswith(("tests/", "scripts/", "src/", "showflow/test_")) for name in whl.namelist()):
        raise SystemExit("Unexpected development files in wheel")
    # Only the approved clips may ship, even if a local WAV has a matching name.
    for names, folder, read in (
        (whl.namelist(), "showflow/keyboard/", whl.read),
        (sdist.getnames(), f"{prefix}/src/showflow/keyboard/", lambda n: sdist.extractfile(n).read()),
    ):
        icon_dir = folder.removesuffix("keyboard/") + "dock_icons/"
        required = {f"{icon_dir}{icon}.png" for icon in
                    ("folder", "compass", "world", "terminal-2", "notes", "list-check", "apps", "code")}
        if {n for n in names if n.startswith(icon_dir) and n.endswith(".png")} != required:
            raise SystemExit("Unexpected or missing Dock icons")
        notice = icon_dir + "Tabler-LICENSE.txt"
        if notice not in names or read(notice) != Path("src/showflow/dock_icons/Tabler-LICENSE.txt").read_bytes():
            raise SystemExit("Missing or modified Tabler license")
        clips = sorted(n for n in names if n.lower().endswith(".wav"))
        digest = sha256()
        for name in clips:
            if name != folder + Path(name).name:
                raise SystemExit(f"Unexpected audio file {name}")
            digest.update(Path(name).name.encode() + b"\0" + sha256(read(name)).digest())
        if len(clips) != 35 or digest.hexdigest() != "7b8299ee1443140ecf1fe1fd2fc1928f2034d4ec09e2cd81936ac87a4422f2ba":
            raise SystemExit("Missing or changed keyboard samples")
        for name in names:
            if Path(name).name in {"dock.png", "tide.png", ".pypirc"} or name.endswith(
                (".mp4", ".gif", ".onnx", ".safetensors", ".bin", ".pem", ".key")
            ) or Path(name).name.startswith(".env"):
                raise SystemExit(f"Unexpected asset or secret file {name}")
        for expected in ("LICENSE", "THIRD_PARTY.md", "Inter-LICENSE.txt", "Ubuntu-LICENSE.txt", "DejaVu-LICENSE.txt", "DejaVuSansMono-Bold.ttf"):
            if not any(Path(name).name == expected for name in names):
                raise SystemExit(f"Missing {expected}")
