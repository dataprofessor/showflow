"""Validate both distributions before granting a job publishing credentials."""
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
        "lesson.py", "timed_captions.py", "lower_third.py", "themes.py", "caption_preview.py", "series.py", "caption_content.py", "page_fit.py", "quick.py", "planning.py", "observation.py", "local_mcp.py", "evidence.py", "privacy.py", "splice.py", "studio.py", "_apple_terminal.py", "terminal.swift", "_stage.py", "_terminal_window.py", "cli.py", "cursor.js", "editor.html",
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
    for names in (whl.namelist(), sdist.getnames()):
        for name in names:
            if Path(name).name in {"dock.png", "tide.png", ".pypirc"} or name.endswith(
                (".wav", ".mp4", ".gif", ".onnx", ".safetensors", ".bin", ".pem", ".key")
            ) or Path(name).name.startswith(".env"):
                raise SystemExit(f"Unexpected asset or secret file {name}")
        for expected in ("LICENSE", "THIRD_PARTY.md", "Inter-LICENSE.txt", "Ubuntu-LICENSE.txt", "DejaVu-LICENSE.txt", "DejaVuSansMono-Bold.ttf"):
            if not any(Path(name).name == expected for name in names):
                raise SystemExit(f"Missing {expected}")
