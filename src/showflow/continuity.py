"""Deterministic teaching checks. No execution or inference of success from plans."""
import re
from urllib.parse import urlsplit

DETAILS = ("beginner", "standard", "advanced")
BROWSER = {"browser", "app", "notebook"}
STAGES = {
    "repository": ("browser", "Show the repository, README and relevant project folder"),
    "clone": ("terminal", "Clone the repository using its actual remote and show the created folder"),
    "download": ("browser", "Download the repository ZIP and show the saved archive"),
    "extract": ("terminal", "Extract the ZIP and show the resulting folder"),
    "navigate": ("terminal", "Navigate to the application directory"),
    "inspect": ("terminal", "Confirm the entry point, dependency files and assets"),
    "environment": ("terminal", "Create an isolated environment for the supported runtime"),
    "activate": ("terminal", "Activate it and confirm the active interpreter"),
    "dependencies": ("terminal", "Install dependencies from the project manifest"),
    "launch": ("terminal", "Run the documented application command"),
    "confirm": ("terminal", "Confirm successful startup and the reported server URL"),
    "localhost": ("app", "Open the actual local URL from the terminal"),
    "verify": ("app", "Interact with the application and verify the expected output"),
    "run": ("terminal", "Run the script and show its output"),
    "result": ("terminal", "Check the result against the expected output"),
    "open": ("notebook", "Introduce the notebook from the top"),
    "kernel": ("notebook", "Select the kernel or connect the Colab runtime"),
    "data": ("notebook", "Verify access to the required data"),
    "imports": ("notebook", "Execute the imports in order"),
    "cells": ("notebook", "Run the dependent cells and verify outputs"),
    "endpoint": ("browser", "Test the endpoint and verify the response"),
    "credentials": ("terminal", "Configure credentials privately and verify access without showing secrets"),
    "request": ("terminal", "Send a safe request and check its response"),
    "dataset": ("editor", "Load the dataset and inspect its shape"),
    "preprocess": ("editor", "Show preprocessing and validate the features"),
    "train": ("editor", "Train the model and show completion"),
    "evaluate": ("editor", "Evaluate on held-out examples and interpret the metric"),
    "artifact": ("editor", "Locate and load the trusted saved model"),
    "schema": ("editor", "Check the input schema and prepare one example"),
    "predict": ("editor", "Run and verify a prediction"),
    "image": ("terminal", "Prepare and check the container image"),
    "container": ("terminal", "Start the container with the required port mapping"),
    "test": ("terminal", "Run local checks and inspect results"),
    "configure": ("browser", "Review deployment configuration privately"),
    "deploy": ("browser", "After approval, deploy and verify the deployed URL"),
}
TOOLS = {"terminal": "Terminal", "editor": "VS Code", "notebook": "Google Colab",
         "app": "Browser", "browser": "Browser"}


def route(intent):
    # A path such as /deploy-ml-model/app must not turn a local run into deployment.
    def target(match):
        url = match[0]
        return " notebook " if url.endswith(".ipynb") else " " + (location(url) or "") + " "

    text = re.sub(r"https?://\S+", target, intent.lower())
    words = set(re.findall(r"[a-z0-9]+", text))
    repo = bool(words & {"repository", "repo", "github", "clone", "zip"})
    local = bool(words & {"localhost", "locally", "local", "run", "launch", "start", "setup", "install", "clone", "download"})
    if words & {"docs", "documentation", "tour"} and not (repo and local):
        return []
    if words & {"ipynb", "notebook", "colab", "jupyter"} and "streamlit" not in words:
        return "open kernel data imports cells".split()
    prefix = []
    if repo and local:
        acquisition = ["download", "extract"] if "zip" in words else ["clone"]
        prefix = ["repository", *acquisition, "navigate", "inspect"]
    if prefix and not words & {"local", "locally", "localhost", "run", "launch", "start", "setup", "install"}:
        return prefix
    setup = "environment activate dependencies".split()
    if prefix and "streamlit" in words and words & {"local", "locally", "localhost", "run", "launch"}:
        steps = setup + "launch confirm localhost verify".split()
    elif "docker" in words:
        steps = "image container localhost verify".split()
    elif words & {"deploy", "deployment"}:
        steps = "test configure deploy".split()
    elif "fastapi" in words:
        steps = setup + "launch confirm localhost endpoint".split()
    elif "api" in words and not prefix:
        steps = "dependencies credentials request".split()
    elif "model" in words and words & {"saved", "prediction", "predict"}:
        steps = "artifact schema predict".split()
    elif "ml" in words or {"machine", "learning"} <= words:
        steps = "dataset preprocess train evaluate".split()
    elif words & {"script", "py"} and "streamlit" not in words and "localhost" not in words:
        steps = setup + ["run", "result"]
    elif prefix and words & {"setup", "install"} and not words & {"run", "localhost", "launch", "start"}:
        steps = setup
    elif prefix or ("streamlit" in words and local):
        steps = setup + "launch confirm localhost verify".split()
    else:
        return []
    return prefix + steps


def outline(stages, detail):
    result = []
    for stage in stages:
        surface, objective = STAGES[stage]
        if detail == "beginner":
            objective += {
                "repository": ". Point out the supported runtime and installation instructions",
                "clone": ". Show where the terminal starts",
                "navigate": ". Print the working directory and compare it with the README",
                "environment": ". Check the runtime version first",
                "activate": ". Point out the change in the shell prompt",
                "dependencies": ". Explain how to recognize a successful install",
                "confirm": ". Point out the hostname and port",
                "kernel": ". Show the runtime menu and connection status",
                "run": ". Explain how to recognize a successful exit",
            }.get(stage, "")
        if detail == "advanced":
            objective = {
                "environment": "Show the environment creation command",
                "activate": "Show activation and interpreter path",
                "dependencies": "Show the install command and result",
                "navigate": "Show the working directory change",
            }.get(stage, objective)
        result.append(dict(stage=stage, surface=surface, tool=TOOLS[surface], objective=objective))
    return result


def location(url):
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return None
    if host == "github.com":
        return "repository"
    if host in {"localhost", "127.0.0.1", "::1"}:
        return "localhost"


def identify(scene):
    if scene.get("role") in ("preview", "recap"):
        return None
    if scene.get("stage"):
        return scene["stage"]
    if scene.get("launch") and scene.get("surface") == "terminal":
        return "launch"
    text = str(scene.get("objective") or scene.get("title") or scene.get("caption", "")).lower()
    if re.search(r"\b(localhost|127\.0\.0\.1)\b", text):
        return "localhost"
    if re.search(r"\b(github|repository)\b", text):
        return "repository"
    return location(scene.get("url", ""))


def capture_observation(page, step, workspace):
    """Retain only broad URL classes and checked outcomes, never raw URLs or text."""
    surface = step["surface"] if workspace else "browser"
    row = {"surface": surface}
    if surface in ("browser", "app"):
        stage = location(page.url)
        if stage:
            row.update(stage=stage, evidence="Observed browser location")
    if surface == "terminal" and step.get("launch") and workspace.launched:
        row.update(stage="launch", evidence="Command visible and server accepted connection")
    return row


def _bridge(ids):
    if "repository" in ids and "localhost" in ids[ids.index("repository"):]:
        return route("repository to localhost" + (" zip" if "download" in ids else ""))
    return []


_PLANNING = object()


def evaluate(plan, observed=_PLANNING, *, browser_only=False):
    """Compare ordered objectives or independently supplied observations with a route."""
    review = observed is not _PLANNING
    scenes = observed if review else plan.get("scenes") or plan.get("outline", [])
    if not isinstance(scenes, list):
        raise ValueError("Supply an ordered list of scenes")
    sequence = []
    for i, scene in enumerate(scenes, 1):
        if isinstance(scene, str) and not review:
            scene = {"objective": scene}
        if not isinstance(scene, dict):
            raise ValueError("Use scene objects for review")
        stage = identify(scene)
        if stage:
            sequence.append((i, stage, scene))
    ids = [stage for _, stage, _ in sequence]
    required = plan["workflow"] if "workflow" in plan else route(plan.get("intent", ""))
    if not required and review:
        planned = [identify(s if isinstance(s, dict) else {"objective": s})
                   for s in (plan.get("scenes") or plan.get("outline", []))]
        required = _bridge(planned)
    required = required or _bridge(ids)
    report = dict(workflow=required, phase="review" if review else "planning", missing=[], optional=[],
                  completed_before=[], abbreviated=[], unsupported=[], unverified=[], transitions=[])
    if not sequence and scenes and all(isinstance(s, dict) and s.get("role") in ("preview", "recap") for s in scenes):
        return report
    if not isinstance(required, list) or any(not isinstance(key, str) or key not in STAGES for key in required):
        raise ValueError("Use known workflow stage identifiers")
    for field in ("completed_before", "abbreviated"):
        values = plan.get(field, [])
        if not isinstance(values, list) or any(stage not in required for stage in values):
            raise ValueError(f"{field} must list stages in this workflow")
    previous = 0
    prior_stage = None
    gap = []
    for stage in required:
        surface, action = STAGES[stage]
        item = next(((i, s) for i, key, s in sequence if key == stage and i > previous), None)
        if stage in plan.get("completed_before", []):
            report["completed_before"].append(stage)
            continue
        if stage in plan.get("abbreviated", []):
            report["abbreviated"].append(stage)
            continue
        if (browser_only and surface not in BROWSER) or (
            item and not review and item[1].get("surface") in BROWSER and surface not in BROWSER
        ):
            report["unsupported"].append(stage)
        if item is None:
            gap.append(stage)
            report["missing"].append(action)
            continue
        index, scene = item
        if review and (not isinstance(scene.get("evidence"), str) or not scene["evidence"].strip()
                       or scene.get("surface") not in (BROWSER if surface in BROWSER else {surface})):
            report["unverified"].append(stage)
        report["transitions"].append(dict(previous=previous, previous_stage=prior_stage,
                                          scene=index, stage=stage, check=action, missing=gap))
        previous, prior_stage, gap = index, stage, []
    if required and plan.get("instructional_detail") == "beginner":
        report["optional"].append("Explain why each command is needed before typing it")
    return report
