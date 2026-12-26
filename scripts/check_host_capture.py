"""Opt-in host smoke test. Run from a directory where a new MP4 may be written."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from showflow import Recorder, capabilities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", action="store_true", help="Also open a real shell and verify Python output")
    parser.add_argument("--output", type=Path, default=Path("host-check.mp4"))
    args = parser.parse_args()
    info = capabilities()
    print(json.dumps(info, indent=2), flush=True)
    if not info["side_by_side"] or (args.terminal and not info["terminal"]):
        raise SystemExit("Check the prerequisites above and run showflow doctor.")
    if args.output.exists():
        raise FileExistsError(args.output)

    import pydoc
    server = pydoc._start_server(pydoc._url_handler, "127.0.0.1", 0)
    try:
        if not server.serving:
            raise RuntimeError(server.error)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "demo.py"
            original = 'print(len("Python"))\n'
            source.write_text(original)
            with Recorder(root / "check", resolution="1080p", fps=30, backend="auto") as rec:
                rec.open_editor(source, window="code")
                rec.open(server.url + "builtins.html", window="docs", ready_selector="body")
                rec.expect_text("builtins")
                rec.switch_window("code")
                rec.layout("side-by-side", windows=["code", "docs"])
                rec.replace("Python", "Showflow")
                rec.save()
                rec.layout("single", window="code")
                if args.terminal:
                    rec.open_terminal(window="terminal")
                    result = rec.run("python demo.py", expect_output="8")
                    if result.stdout.strip() != "8":
                        raise RuntimeError("Unexpected Python output")
            if source.read_text() != original:
                raise RuntimeError("Original source changed")
            rec.export(str(args.output))
    finally:
        server.stop()
    subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,duration",
                    str(args.output)], check=True)


if __name__ == "__main__":
    main()
