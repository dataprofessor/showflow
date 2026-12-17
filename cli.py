import argparse
from importlib.metadata import version

from . import credentials, stock_voice


def main():
    parser = argparse.ArgumentParser(
        prog="showflow", description="Check installation and manage narration voices and credentials."
    )
    parser.add_argument("--version", action="version", version="Showflow " + version("showflow"))
    parser.add_argument("action", choices=["doctor", "configure", "download", "voices", "clear-cache"])
    action = parser.parse_args().action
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
