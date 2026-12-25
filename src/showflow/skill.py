"""Offline Agent Skills bundled with Showflow."""
import argparse
import errno
import hashlib
import os
import sys
import tempfile
from importlib.resources import files
from pathlib import Path
import shutil

TARGETS = {"codex": ".agents/skills", "claude": ".claude/skills"}


def _bundles():
    root = files("showflow").joinpath("skills")
    return {p.name: p for p in root.iterdir() if p.joinpath("SKILL.md").is_file()}


def list_skills():
    """Return the available skill names in stable order."""
    return sorted(_bundles())


def read(name):
    """Read an installed package's skill instructions without accessing the network."""
    if name not in (bundles := _bundles()):
        raise ValueError(f"Unknown Showflow skill: {name}")
    return bundles[name].joinpath("SKILL.md").read_text(encoding="utf-8")


def _copy(source, dest):
    for child in source.iterdir():
        target = dest / child.name
        if child.is_dir():
            target.mkdir()
            _copy(child, target)
        else:
            with target.open("xb") as stream:
                stream.write(child.read_bytes())


def install(directory):
    """Copy missing skill folders only. Return the newly created directories."""
    root = Path(directory).expanduser()
    if root.is_symlink() or (not root.is_absolute() and any(p.is_symlink() for p in root.parents)):
        raise ValueError(f"Choose a skills directory without symbolic links: {root}")
    root.mkdir(parents=True, exist_ok=True)
    created = []
    for name, source in sorted(_bundles().items()):
        dest = root / name
        try:
            dest.mkdir()
        except FileExistsError:
            continue
        try:
            _copy(source, dest)
        except BaseException:
            shutil.rmtree(dest, ignore_errors=True)
            raise
        created.append(dest)
    return created


# Increment when the discovery instructions change. The recording guidance itself
# always comes from the active environment, even for older global installations.
_DISCOVERY_REVISION = 1


def _discovery(name):
    front = read(name).split("\n---\n", 1)[0]
    text = f"""{front}
---

# Load the active Showflow instructions

Use the project's trusted Python environment. Check which Showflow installation
is active with `showflow --version`. Run `showflow skills --show {name} --full`
in that environment and follow its instructions, including the attached references.
Never run an untrusted executable from the working directory. If the command is
missing or unsupported, explain the problem and ask before changing the environment.
Never fabricate a demonstration or claim an unverified result.
"""
    data = text.encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()
    return data + f"<!-- showflow-loader {_DISCOVERY_REVISION} {digest} -->\n".encode()


def _redirected(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _refresh(dest, name):
    """Only replace older, unmodified Showflow loaders. Never follow skill links."""
    path = dest / "SKILL.md"
    if _redirected(dest) or _redirected(path) or not path.is_file():
        return False
    original = path.read_bytes()
    body, marker, tail = original.rpartition(b"<!-- showflow-loader ")
    if not marker:
        return False
    revision, _, checksum = tail.partition(b" ")
    if not revision.isdigit() or len(revision) > 8 or int(revision) >= _DISCOVERY_REVISION:
        return False
    if checksum != hashlib.sha256(body).hexdigest().encode() + b" -->\n":
        return False
    with tempfile.NamedTemporaryFile(dir=dest, delete=False) as temp:
        pending = Path(temp.name)
    try:
        pending.write_bytes(_discovery(name))
        if _redirected(path) or path.read_bytes() != original:
            return False
        pending.replace(path)
        return True
    finally:
        pending.unlink(missing_ok=True)


def _agents():
    return [agent for agent in TARGETS if shutil.which(agent)
            or (Path.home() / f".{agent}").is_dir()
            or Path(f".{agent}").is_dir()]


def _roots(global_mode, agent=None):
    base = Path.home() if global_mode else Path.cwd()
    targets = [agent] if agent else ["codex"] + (["claude"] if "claude" in _agents() else [])
    return [base / TARGETS[key] for key in targets]


def _safe_root(root):
    if _redirected(root) or _redirected(root.parent):
        raise ValueError(f"Refusing redirected agent directory: {root}")


def _activate(root, name, source, global_mode):
    _safe_root(root)
    root.mkdir(parents=True, exist_ok=True)
    dest = root / name
    if os.path.lexists(dest):
        if global_mode and _refresh(dest, name):
            return "Updated loader"
        if dest.is_symlink() and not dest.exists():
            return "Skipped broken link (review and remove it before reinstalling)"
        return "Skipped existing"
    if not global_mode:
        try:
            dest.symlink_to(Path(source).resolve(), target_is_directory=True)
            return "Linked"
        except OSError as exc:
            if exc.errno not in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP) and getattr(exc, "winerror", None) != 1314:
                raise
            # Keep the scope local even on Windows without symlink privileges.
    dest.mkdir()
    try:
        (dest / "SKILL.md").write_bytes(_discovery(name))
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return "Installed global loader" if global_mode else "Links unavailable, installed project loader"


def suggest():
    """Best-effort interactive maintenance, with no changes to unattended runs."""
    if (not sys.stdin or not sys.stderr or not sys.stdin.isatty() or not sys.stderr.isatty()
            or os.environ.get("CI") or os.environ.get("SHOWFLOW_HEADLESS")):
        return
    try:
        names = list_skills()
        # Check both global locations even when an agent isn't on PATH today.
        for relative in TARGETS.values():
            root = Path.home() / relative
            _safe_root(root)
            for name in names:
                _refresh(root / name, name)
        agents = _agents()
        if agents and any(not any((root / name / "SKILL.md").is_file()
                                  for root in (_roots(False, agent)[0], _roots(True, agent)[0]))
                          for agent in agents for name in names):
            print(f"Detected {', '.join(agents)}. Run showflow skills to enable recording guidance.",
                  file=sys.stderr)
    except (OSError, ValueError, RuntimeError):
        return


def main(argv=None, *, legacy=True):
    parser = argparse.ArgumentParser(prog="showflow skill" if legacy else "showflow skills",
                                     description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--list", action="store_true")
    group.add_argument("--show", choices=list_skills())
    group.add_argument("--install", nargs="?", const="", metavar="DIRECTORY",
                       help="Copy a standalone snapshot to a directory or --agent target")
    parser.add_argument("--full", action="store_true", help="Include references with --show")
    parser.add_argument("--agent", choices=TARGETS, help="Select a single agent")
    parser.add_argument("-g", "--global", dest="global_mode", action="store_true",
                        help="Install discovery instructions in your home directory")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip the installation prompt")
    args = parser.parse_args(argv)
    if args.full and not args.show:
        parser.error("--full requires --show")
    if (args.list or args.show) and (args.agent or args.global_mode or args.yes):
        parser.error("Choose either inspection or installation")
    if args.show:
        print(read(args.show), end="")
        if args.full:
            refs = _bundles()[args.show].joinpath("references")
            if refs.is_dir():
                for ref in sorted(refs.iterdir(), key=lambda p: p.name):
                    if ref.name.endswith(".md"):
                        print("\n" + ref.read_text(encoding="utf-8"), end="")
        return
    if args.list or (legacy and args.install is None and not (args.agent or args.global_mode or args.yes)):
        print(*list_skills(), sep="\n")
        return
    try:
        if args.install is not None:
            if args.global_mode or bool(args.install) == bool(args.agent):
                parser.error("Use --install DIRECTORY or --install --agent NAME for a snapshot")
            root = Path(args.install or TARGETS[args.agent]).expanduser()
            created = install(root)
            for name in list_skills():
                print("Installed" if root / name in created else "Skipped existing", root / name)
            return
        roots = _roots(args.global_mode, args.agent)
        if not args.global_mode and Path.cwd() == Path.home():
            parser.error("Choose a project directory or use --global from home")
        if not args.yes:
            if not sys.stdin.isatty():
                parser.error("Use --yes for non-interactive installation or --list to inspect")
            print("Install global discovery instructions in" if args.global_mode else "Link project skills in",
                  *roots, sep="\n  ")
            if input("Continue? [y/N] ").strip().lower() not in ("y", "yes"):
                return
        for root in roots:
            _safe_root(root)
        for root in roots:
            for name, source in sorted(_bundles().items()):
                status = _activate(root, name, source, args.global_mode)
                print(status, root / name)
                if status == "Linked":
                    print("Keep this local. Suggested .gitignore entry:", "/" + (root / name).relative_to(Path.cwd()).as_posix())
    except (OSError, ValueError, EOFError) as exc:
        parser.error(str(exc))
