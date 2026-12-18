"""Run from examples/terminal on macOS 15+."""
import sys
from showflow import Recorder

if sys.platform != "darwin":
    raise SystemExit("This example requires Apple Terminal on macOS.")

with Recorder(environment="macos", fps=30) as rec:
    rec.open_terminal(shell="zsh")
    missing = rec.run("python3 visits.py Sunday", check=False)
    assert missing.returncode == 1 and "No data for Sunday" in missing.stdout
    rec.run("cat visits.csv")
    result = rec.run("python3 visits.py Friday")
    assert result.stdout.strip() == "Friday: 210 visits", repr(result.stdout)
rec.export("mac-terminal.mp4")
