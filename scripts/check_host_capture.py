"""Opt-in host smoke test. Run from a directory where a new MP4 may be written."""
import argparse
import faulthandler
import json
from pathlib import Path
import subprocess
import tempfile

from showflow import Recorder, capabilities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", action="store_true", help="Also open a real shell and verify Python output")
    parser.add_argument("--output", type=Path, default=Path("host-check.mp4"))
    parser.add_argument("--watchdog", type=int, help="Dump the stack and exit after this many seconds (CI only)")
    args = parser.parse_args()
    if args.watchdog:
        faulthandler.dump_traceback_later(args.watchdog, exit=True)
    info = capabilities()
    print(json.dumps(info, indent=2), flush=True)
    if not info["side_by_side"] or (args.terminal and not info["terminal"]):
        raise SystemExit("Check the prerequisites above and run showflow doctor.")
    if args.output.exists():
        raise FileExistsError(args.output)

    import pydoc
    import http.server
    import socketserver
    import threading

    class Docs(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/builtins.html":
                self.send_error(404)
                return
            data = pydoc._url_handler(self.path, "text/html").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    # A loopback-only socket avoids HTTPServer's reverse host lookup.
    server = socketserver.TCPServer(("127.0.0.1", 0), Docs)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "demo.py"
            original = 'print(len("Python"))\n'
            source.write_text(original)
            with Recorder(root / "check", resolution="1080p", fps=30, backend="auto") as rec:
                print("Starting open_editor", flush=True)
                rec.open_editor(source, window="code")
                if args.watchdog and info["platform"] == "macos":
                    editor = rec._native().page
                    print("Host scale", editor._host_scale)
                    import os
                    if os.getenv("SHOWFLOW_PROBE_PORT_FILE"):
                        port = rec._desk.root / "code/profile/DevToolsActivePort"
                        Path(os.environ["SHOWFLOW_PROBE_PORT_FILE"]).write_text(port.read_text().splitlines()[0])
                    Path("editor.jpg").write_bytes(editor._mac_frame(1920, 94))
                print("Starting open", flush=True)
                rec.open(f"http://127.0.0.1:{server.server_address[1]}/builtins.html", window="docs", ready_selector="body")
                print("Starting expect_text", flush=True)
                rec.expect_text("builtins")
                print("Starting switch_window", flush=True)
                rec.switch_window("code")
                print("Starting layout", flush=True)
                rec.layout("side-by-side", windows=["code", "docs"])
                print("Starting replace", flush=True)
                rec.replace("Python", "Showflow")
                print("Starting save", flush=True)
                rec.save()
                print("Starting layout", flush=True)
                rec.layout("single", window="code")
                if args.terminal:
                    print("Starting open_terminal", flush=True)
                    rec.open_terminal(window="terminal")
                    print("Starting run", flush=True)
                    result = rec.run("python demo.py", expect_output="8")
                    if result.stdout.strip() != "8":
                        raise RuntimeError("Unexpected Python output")
            if source.read_text() != original:
                raise RuntimeError("Original source changed")
            print("Starting export", flush=True)
            rec.export(str(args.output))
    finally:
        server.shutdown()
        server.server_close()
    subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,duration",
                    str(args.output)], check=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        faulthandler.cancel_dump_traceback_later()
