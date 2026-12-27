"""Assemble a new browser project from captured frames, never from rendered video."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import wave

from .evidence import audit


def _load(project, scene):
    root = project.root
    info = json.loads((root / "project.json").read_text())
    edits = json.loads((root / "timeline.json").read_text())
    evidence = info.get("evidence", {})
    if (evidence.get("capture_method") != "playwright" or
            evidence.get("authenticity") != "strict" or not info.get("layered") or
            len(evidence["events"]) != len(info["scenes"])):
        raise ValueError("Use strict, editable browser projects with capture evidence")
    if type(scene) is not int or not 1 <= scene <= len(info["scenes"]):
        raise ValueError("Choose a one-based capture scene number")
    matches = [e for e in edits if e["scene"] == scene]
    if len(matches) != 1:
        raise ValueError("Choose a scene occurring exactly once in the timeline")
    script = root / "narration.json"
    return info, edits, matches[0], json.loads(script.read_text()) if script.exists() else {}


def replace_scene(base, number, other, source_scene, output, preserve_narration=True):
    target = Path(output).expanduser().absolute()
    if target.suffix != ".project":
        target = Path(str(target) + ".project")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    info, edits, old, script = _load(base, number)
    donor, _, new, voice = _load(other, source_scene)
    for key in ("version", "fps", "scale", "height", "top", "frame", "cursor", "os"):
        if info[key] != donor[key]:
            raise ValueError(f"Project mismatch: {key}")
    i, j = number - 1, source_scene - 1
    info["scenes"][i] = donor["scenes"][j]
    event = donor["evidence"]["events"][j]
    evidence = info["evidence"]
    evidence["events"][i] = dict(event, replacement_source_scene=source_scene,
                                 source_presentation=donor["evidence"].get("presentation"))
    edits[edits.index(old)] = dict(new, scene=number, enabled=old.get("enabled", True))
    if type(preserve_narration) is not bool:
        raise TypeError("Use a boolean preserve_narration")
    use_take=not preserve_narration or str(number) not in script
    if use_take:
        script.pop(str(number), None)
        if str(source_scene) in voice:
            script[str(number)] = voice[str(source_scene)]
    # Teaching evidence must describe the replacement, never the discarded take.
    if "teaching_evidence" in info:
        proof=info["teaching_evidence"]
        proof.pop(str(number),None)
        if str(source_scene) in donor.get("teaching_evidence",{}):
            proof[str(number)]=donor["teaching_evidence"][str(source_scene)]

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        root = Path(tmp)/"new"
        root.mkdir(mode=0o700)
        assets = root/"capture"
        assets.mkdir()
        for index,(key,spec) in enumerate(script.items(),1):
            if "file" not in spec:
                continue
            origin=other if use_take and key==str(number) else base
            source=(origin.root/spec["file"]).resolve(strict=True)
            if not source.is_relative_to(origin.root.resolve()) or source.suffix.lower()!=".wav":
                raise ValueError("Use project-local WAV files")
            with wave.open(str(source),"rb") as audio:
                if not audio.getnframes():
                    raise ValueError("Empty WAV file")
            spec["file"]=f"voice-{index}.wav"
            shutil.copyfile(source,root/spec["file"])

        def copy(project, key, suffix):
            if not re.fullmatch("[0-9a-f]{64}", key):
                raise ValueError("Invalid asset reference")
            name = key + suffix
            if (assets/name).exists():
                return
            data = (project.root/"capture"/name).read_bytes()
            if hashlib.sha256(data).hexdigest() != key:
                raise ValueError("Modified asset")
            (assets/name).write_bytes(data)

        for n, scene in enumerate(info["scenes"]):
            source = other if n == i else base
            for _, key, _ in scene["runs"]:
                copy(source, key, ".jpg")
            for _, key in scene["bars"]:
                copy(source, key, ".png")
        for atlas in info["sprites"].values():
            for key in atlas.values():
                copy(base, key, ".png")
        if info.get("art"):
            copy(base, info["art"], ".png")
        evidence["warnings"] = audit(root, info)
        for n, event in enumerate(evidence["events"], 1):
            if event["action"] in ("click", "press", "type", "scene") and not event.get("outcome"):
                evidence["warnings"].append(f"Scene {n}: outcome not asserted")
        for filename, value in (("project", info), ("timeline", edits), ("narration", script)):
            (root/(filename+".json")).write_text(json.dumps(value, indent=2))
        shutil.copyfile(Path(__file__).with_name("editor.html"), root/"editor.html")
        root.rename(target)
    return type(base).load(target)
