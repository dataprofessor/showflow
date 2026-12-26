"""Direct teaching edits using captured frames, observed outcomes and checked sources."""
from dataclasses import asdict
import json
from .api import Narration, export
from .voice_plan import prepare, sequence
from .teaching import labels


def _typing_step(row):
    meta = row.get("geometry", {})
    return (row.get("native") and row.get("surface") == "editor"
            and row.get("sync") == "action" and meta.get("action") == "code_selection"
            and "selection_at" not in meta and row.get("keystrokes"))


def direct(edits, teaching, proof, preview=None, recap=None):
    for edit in edits:
        stages=labels(teaching,edit.get("stage"))
        if not edit.get("explicit_hold"):
            edit.update(teaching_pause=teaching._pause(stages,edit.get("geometry",{})),
                        wait_for_viewer=bool({"prediction","follow-along"}.intersection(stages)))
    # Short narrated typing steps already wait for both the keys and speech.
    # Reserve longer code-along pauses for the end of each continuous block.
    for edit, following in zip(edits, edits[1:]):
        if (not edit.get("explicit_hold") and not edit.get("wait_for_viewer")
                and edit.get("window_id") == following.get("window_id")
                and _typing_step(edit) and _typing_step(following)):
            edit["teaching_pause"] = 0
    results=[e for e in edits if "result" in e.get("stage",[]) and proof.get(str(e["scene"]))]
    if not results:
        if teaching.preview or teaching.recap or (teaching.grounding=="strict" and teaching.verify_result):
            raise ValueError("Verify a result scene before requesting a preview, recap or strict lesson")
        return
    def reuse(source,stage,key,text):
        shot=dict(source,stage=stage,voice_id=key,caption=text,reuse=True,
                  speed=1,hold=0,geometry={},sync="scene",camera=1,
                  teaching_pause=3,wait_for_viewer=False)
        for attr in ("keystrokes","click_sound","cue_s"):
            shot.pop(attr,None)
        return shot
    if teaching.preview:
        edits.insert(0,reuse(preview or results[-1],["preview"],-1,teaching.objective or "Preview the result."))
    if teaching.recap:
        edits.append(reuse(results[-1],["recap","next"],-2,recap or "Review the result. Try a variation."))


def render_lesson(root, report, plan, teaching, output, narration, quality):
    info=json.loads((root/"project.json").read_text())
    edits=json.loads((root/"timeline.json").read_text())
    if report["status"]!="complete" or len(edits)!=9:
        raise ValueError("An uninterrupted verified Streamlit lesson is required")
    proof={}
    info["teaching_refs"]={}
    for edit,step,observed in zip(edits,plan["scenes"],report["steps"],strict=True):
        n=edit["scene"]
        refs=observed["references"]
        if teaching.grounding=="strict":
            teaching._check_sources(refs)
        info["teaching_refs"][str(n)]=refs
        edit.update(stage=labels(teaching,step["stage"]),sources=[r["url"] for r in refs],
                    max_zoom=teaching.behavior()["max_zoom"],sync=step.get("sync","scene"))
        if n in (2,3,4) and edit["geometry"].get("saved"):
            proof[str(n)]="verified saved edit"
        if n==7 and observed["observation"].get("stage")=="launch":
            proof["7"]="Streamlit launched"
        if n==8 and step.get("count_selector") and step.get("count")==5:
            proof["8"]="verified five chart marks"
        if n==9 and all(str(value) in edit["geometry"].get("tooltip","").split() for value in ("Thursday","242")):
            proof["9"]="verified chart tooltip"
    if not {"2","3","4","7","8","9"}<=proof.keys():
        raise ValueError("Missing saved edits, terminal launch or verified tooltip")
    if teaching.code_along:
        edits[5]["stage"].append("follow-along")
    info.update(teaching=asdict(teaching),teaching_evidence=proof)
    intro="Here's the app we'll build. Five daily totals become a bar chart that lets us spot the busiest day."
    recap="We read the file, mapped the columns, and checked the peak. Try changing one value in the file and running the app again."
    lines={}
    if narration:
        voice=Narration() if narration is True else narration
        if voice.provider!="kokoro" or not voice.volume or voice.script:
            raise ValueError("This word-timed lesson requires audible local Kokoro or narration=False")
        for n,step in enumerate(plan["scenes"],1):
            if step.get("narration"):
                lines[n]=prepare(voice,step["narration"],word_timing=True)
        events=[e["geometry"]["event"] for e in edits[4:6]]
        lines[5],lines[6]=sequence(lines[5],plan["scenes"][4]["cues"],events,info["fps"])
        if teaching.preview:
            lines[-1]=prepare(voice,intro,word_timing=True)
        if teaching.recap:
            lines[-2]=prepare(voice,recap,word_timing=True)
    direct(edits,teaching,proof,preview=edits[7],recap=recap)
    (root/"narration.json").write_text(json.dumps({
        str(i):dict(text=step["narration"]) for i,step in enumerate(plan["scenes"],1)
        if step.get("narration")},indent=2))
    (root/"project.json").write_text(json.dumps(info))
    (root/"timeline.json").write_text(json.dumps(edits,indent=2))
    return export(root,output,quality=quality,narration=narration,_planned=lines,
                  pacing="adaptive",captions=not narration,word_captions=bool(narration))
