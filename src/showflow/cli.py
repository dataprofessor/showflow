import argparse
import sys
from importlib import import_module
from importlib.metadata import version

from . import credentials, stock_voice


COMMANDS = ("browser", "profile", "skills", "skill", "agent", "preflight", "benchmark", "mcp", "demo", "export", "instructions", "record", "redact", "repair", "review",
            "stock-voice", "tutorial", "verify")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "capabilities":
        import json
        from .backends import capabilities
        argparse.ArgumentParser(prog="showflow capabilities",
                                description="Print host recording capabilities as JSON.").parse_args(argv[1:])
        print(json.dumps(capabilities(), indent=2))
        return 0
    if argv and argv[0] in COMMANDS:
        if argv[0] in ("profile", "browser"):
            from . import browser_cli
            return browser_cli.main(argv[1:], profile=argv[0]=="profile")
        if argv[0] in ("skill", "skills"):
            from . import skill
            return skill.main(argv[1:], legacy=argv[0] == "skill")
        if argv[0] in ("record", "demo", "agent", "tutorial") and not set(argv).intersection({"--help", "-h"}):
            from .skill import suggest
            suggest()
        if argv[0] in ("preflight", "benchmark"):
            from . import planning
            return planning.main(argv[1:], benchmark=argv[0]=="benchmark")
        if argv[0] == "mcp":
            from . import local_mcp
            return local_mcp.main(argv[1:])
        name = "privacy" if argv[0] == "redact" else argv[0].replace("-", "_")
        module = import_module("." + name, __package__)
        return module.main(argv[1:])

    parser = argparse.ArgumentParser(
        prog="showflow", description="Record, export and narrate walkthroughs. Use showflow COMMAND --help for details."
    )
    parser.add_argument("--version", action="version", version="Showflow " + version("showflow"))
    parser.add_argument("action", choices=[*COMMANDS, "capabilities", "doctor", "configure", "download", "voices", "clear-cache"])
    action = parser.parse_args(argv).action
    if action == "doctor":
        from .skill import suggest
        suggest()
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
