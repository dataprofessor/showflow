import argparse
import sys
from importlib import import_module
from importlib.metadata import version

from . import credentials, stock_voice


COMMANDS = ("agent", "demo", "export", "instructions", "record", "redact", "repair",
            "stock-voice", "tutorial", "verify")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in COMMANDS:
        name = "privacy" if argv[0] == "redact" else argv[0].replace("-", "_")
        module = import_module("." + name, __package__)
        return module.main(argv[1:])

    parser = argparse.ArgumentParser(
        prog="showflow", description="Record, export and narrate walkthroughs. Use showflow COMMAND --help for details."
    )
    parser.add_argument("--version", action="version", version="Showflow " + version("showflow"))
    parser.add_argument("action", choices=[*COMMANDS, "doctor", "configure", "download", "voices", "clear-cache"])
    action = parser.parse_args(argv).action
    if action == "doctor":
        from .doctor import run
        return run()
    if action == "configure":
        credentials.configure()
    elif action == "download":
        stock_voice.download()
    else:
        from .api import Narration
        if action == "voices":
            print(*Narration.voices(), sep="\n")
        else:
            Narration.clear_cache()
