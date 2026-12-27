"""Deterministic lesson outlines and checks against the actual exported sequence."""
from dataclasses import dataclass
import math
import re

if __package__:
    from .caption_content import plain
    from .repair import reading_time
else:
    from caption_content import plain
    from repair import reading_time


_APPROACHES = {
    "learn-by-building": ("prerequisites", "build", "run"),
    "worked-example": ("problem", "solution", "walkthrough", "practice"),
    "mistake-first": ("mistake", "consequence", "correction"),
    "comparison": ("option-a", "option-b", "trade-offs", "recommendation"),
    "prediction": ("question", "prediction", "reveal", "explanation"),
    "progressive-disclosure": ("simple", "extend", "complete"),
    "code-along": ("explanation", "type", "follow-along", "run"),
    "challenge": ("challenge", "hint", "prediction", "solution"),
    "problem-solving": ("problem", "solution", "demonstration"),
    "step-by-step": ("prerequisites", "step"),
    "concept-first": ("concept", "example"),
    "before-and-after": ("before", "change", "after"),
    "troubleshooting": ("symptom", "diagnosis", "fix"),
    "quick-tip": ("tip", "demonstration"),
}
_PROMPTS = {
    "preview":"Show a short preview of the verified result.",
    "build":"Implement one change and show its effect.",
    "run":"Execute the saved code and check the output.",
    "walkthrough":"Trace the key steps of the solution.",
    "practice":"Offer a small variation for the learner.",
    "mistake":"Show a reproducible mistake in a safe workspace.",
    "consequence":"Observe what went wrong.",
    "correction":"Apply the fix.",
    "option-a":"Demonstrate the first option.",
    "option-b":"Repeat the task with the other option.",
    "trade-offs":"Compare the two outcomes under the same conditions.",
    "recommendation":"Explain when to choose each option.",
    "question":"Ask what will happen.",
    "prediction":"Leave time to predict the result.",
    "reveal":"Reveal the actual output.",
    "explanation":"Explain the behavior.",
    "simple":"Start with the smallest working example.",
    "extend":"Add one capability.",
    "complete":"Show the complete example.",
    "type":"Type the change in the editor.",
    "follow-along":"Pause for the viewer to catch up.",
    "challenge":"Give the viewer a specific task.",
    "hint":"Offer a clue before revealing the solution.",
    "recap":"Revisit the verified result and summarize the method.",
    "next":"Suggest a related exercise.",
    "context": "What does the viewer want to accomplish?",
    "problem": "Show what makes the task difficult.",
    "why": "Explain why the viewer needs the next step.",
    "solution": "Name the technique and explain how it helps.",
    "demonstration": "Show the technique on a concrete example.",
    "refinement": "Change one setting and explain its effect.",
    "result": "Verify the expected output in the recording.",
    "prerequisites": "Show the required tools, files or starting state.",
    "step": "Explain the action and show what changes.",
    "concept": "Explain the idea in the viewer's vocabulary.",
    "example": "Apply the idea to a real example.",
    "before": "Show the original behavior.",
    "change": "Demonstrate the change.",
    "after": "Compare the new behavior with the original.",
    "symptom": "Show the actual failure.",
    "diagnosis": "Identify the cause using visible evidence.",
    "fix": "Demonstrate the correction.",
    "tip": "Describe the shortcut and when to use it.",
}
_PACES = {"beginner": "guided", "intermediate": "natural", "advanced": "brisk"}


def choose(objective):
    for pattern,style in [
        (r"debug|troubleshoot|fix|error","troubleshooting"),
        (r"compare|versus|\bvs\b(?!\s+code)","comparison"),
        (r"mistake","mistake-first"),(r"before and after","before-and-after"),
        (r"challenge|quiz","challenge"),(r"predict","prediction"),
        (r"code.along|follow.along","code-along"),
        (r"build|create|develop","learn-by-building"),
        (r"install|set.up|configure","step-by-step"),
        (r"worked example","worked-example"),(r"progressive|incremental","progressive-disclosure"),
        (r"quick|shortcut","quick-tip"),(r"understand|explain|concept","concept-first")]:
        if re.search(pattern,objective,re.I):
            return style
    return "problem-solving"


def preset(defaults, overrides):
    return Teaching(**{**defaults,**overrides})


@dataclass(frozen=True)
class Teaching:
    """Choose a lesson sequence. Stages describe intent, never fabricate actions."""
    approach: str = "auto"
    audience: str = "beginner"
    context: bool = True
    explain_why: bool = True
    verify_result: bool = True

    objective: str = ""
    duration: float | str | None = None
    preview: bool = False
    recap: bool = False
    code_along: bool = False
    adaptive_pauses: bool = True
    grounding: str = "standard"
    official_hosts: tuple[str,...] = ()

    @staticmethod
    def beginner(**options):
        return preset(dict(audience="beginner",recap=True),options)

    @staticmethod
    def code_along_lesson(**options):
        return preset(dict(approach="code-along",code_along=True),options)

    @staticmethod
    def quick_tip(**options):
        return preset(dict(approach="quick-tip",audience="advanced",context=False,explain_why=False),options)

    @staticmethod
    def workshop(**options):
        return preset(dict(approach="learn-by-building",preview=True,recap=True,code_along=True),options)

    @staticmethod
    def troubleshooting(**options):
        return preset(dict(approach="troubleshooting"),options)

    @staticmethod
    def dataprofessor(**options):
        return preset(dict(approach="auto",preview=True,recap=True,grounding="strict"),options)

    def __post_init__(self):
        if not isinstance(self.objective,str):
            raise TypeError("Provide a text objective")
        if self.approach=="auto":
            object.__setattr__(self,"approach",choose(self.objective))
        if self.approach=="code-along":
            object.__setattr__(self,"code_along",True)
        if self.grounding not in ("standard","strict"):
            raise ValueError("Use standard or strict grounding")
        if not isinstance(self.official_hosts,(tuple,list)) or any(
                not isinstance(h,str) or not re.fullmatch(r"[a-z0-9.-]+",h) for h in self.official_hosts):
            raise ValueError("Provide trusted documentation hostnames")
        object.__setattr__(self,"official_hosts",tuple(self.official_hosts))
        if self.duration is not None:
            match=re.fullmatch(r"(\d+(?:\.\d+)?)(s|m)?",str(self.duration))
            if not match or not 0<float(match[1])*(60 if match[2]=="m" else 1)<86400:
                raise ValueError("Specify a positive duration in seconds or minutes")
            object.__setattr__(self,"duration",float(match[1])*(60 if match[2]=="m" else 1))
        if self.approach not in _APPROACHES:
            raise ValueError("Choose an approach from " + ", ".join(_APPROACHES))
        if self.audience not in _PACES:
            raise ValueError("Choose beginner, intermediate or advanced")
        if not all(isinstance(v,bool) for v in (self.context,self.explain_why,self.verify_result,self.preview,self.recap,self.code_along,self.adaptive_pauses)):
            raise TypeError("Teaching switches must be booleans")

    def outline(self):
        steps=list(_APPROACHES[self.approach])
        if self.explain_why:
            steps.insert(1 if self.approach in ("problem-solving","before-and-after","troubleshooting","learn-by-building") else 0,"why")
        if self.context:
            steps.insert(0,"context")
        if self.verify_result:
            steps.append("result")
        if self.preview:
            steps.insert(0,"preview")
        if self.code_along and "follow-along" not in steps:
            steps.insert(steps.index("run") if "run" in steps else len(steps)-int(self.verify_result),"follow-along")
        if self.recap:
            steps.extend(["recap","next"])
        rows=[]
        for s in steps:
            prompt=_PROMPTS[s]
            if s=="context" and self.objective:
                prompt+=" Goal: "+self.objective
            if s in ("build","solution","concept","explanation","step"):
                prompt+=" "+self.behavior()["guidance"]
            row=dict(stage=s,prompt=prompt)
            if self.duration:
                row["target_s"]=round(self.duration/len(steps),2)
            rows.append(row)
        return rows

    def next_step(self, completed=(), *, failure=False, verified=False):
        """Recommend one teaching move from observed progress, never execute it."""
        seen=set(labels(self,list(completed))) if completed else set()
        if failure and "fix" not in seen:
            stage=next((s for s in ("symptom","diagnosis","fix") if s not in seen),"fix")
        else:
            order=[r["stage"] for r in self.outline() if r["stage"]!="preview"]
            if self.approach=="learn-by-building":
                if self.audience=="beginner":
                    order.insert(order.index("build"),"concept")
                if self.verify_result and self.audience!="advanced":
                    order.insert(order.index("result"),"prediction")
            if self.recap and "result" not in order:
                order.insert(order.index("recap"),"result")
            stage=next((s for s in order if s not in seen or (s=="result" and not verified)),None)
        if stage is None:
            return None
        prompt=_PROMPTS[stage]
        if stage in ("concept","build","solution"):
            prompt+=" "+self.behavior()["guidance"]
        return dict(stage=stage,prompt=prompt,pause_s=self._pause([stage],{}))

    def behavior(self):
        speed,zoom,focus,guidance={
            "beginner":(72,1.35,"token","Explain prerequisites, define new terms and give reasons."),
            "intermediate":(105,1.2,"expression","Summarize prerequisites and explain the key expression."),
            "advanced":(145,1.08,"block","Focus on implementation details and trade-offs."),
        }[self.audience]
        return dict(typing_speed=speed,max_zoom=zoom,focus=focus,guidance=guidance)

    def focus_code(self, source, term):
        """Return a literal span of visible Python, with audience-specific context."""
        import ast
        if not term or term not in source:
            raise ValueError("Focus target is absent from the source")
        if self.audience=="beginner":
            return term
        try:
            tree=ast.parse(source)
        except SyntaxError:
            return term
        kind=ast.Call if self.audience=="intermediate" else ast.stmt
        spans=[ast.get_source_segment(source,node) for node in ast.walk(tree) if isinstance(node,kind)]
        return min((s for s in spans if s and term in s),key=len,default=term)

    def pause_for(self, intent, complexity=0):
        bounds={"concept":(1,2),"code":(3,6),"chart":(3,5),"error":(2,4),
                "prediction":(4,8),"follow-along":(5,10),"result":(3,5)}
        if intent not in bounds or not isinstance(complexity,(float,int)) or not math.isfinite(complexity) or complexity<0:
            raise ValueError("Choose a supported pause intent and nonnegative complexity")
        low,high=bounds[intent]
        weight={"beginner":.5,"intermediate":.25,"advanced":0}[self.audience]
        return round(low+(high-low)*min(1,weight+complexity/20),2)

    def _pause(self,stages,geometry):
        if not self.adaptive_pauses:
            return 0
        for stage in ("prediction","follow-along","result","concept","symptom","build","type"):
            if stage in stages:
                intent={"symptom":"error","build":"code","type":"code"}.get(stage,stage)
                return self.pause_for(intent,geometry.get("lines",0))
        if geometry.get("chart_marks"):
            return self.pause_for("chart",geometry["chart_marks"]**.5)
        return 0

    def _check_sources(self, refs):
        from urllib.parse import urlsplit
        from datetime import datetime
        hosts={"docs.streamlit.io","code.visualstudio.com","pandas.pydata.org","docs.python.org",*self.official_hosts}
        if not refs:
            raise ValueError("Supply checked official documentation for each scene")
        for ref in refs:
            url=urlsplit(ref["url"])
            query=" ".join(ref["query"].split())
            if (url.scheme!="https" or url.hostname not in hosts or url.username is not None
                    or url.query or url.port not in (None,443) or not query
                    or query not in " ".join(ref["excerpt"].split())
                    or not datetime.fromisoformat(ref["checked"]).tzinfo):
                raise ValueError("Expected a checked excerpt from official documentation")

    def assess(self, report, *, reviewer=None):
        """Optionally send a copy of structural checks to a user-selected reviewer."""
        from copy import deepcopy
        result=deepcopy(report)
        if reviewer is not None:
            result["external_review"]=reviewer(self.outline(),deepcopy(report))
        return result

    def _budget(self, stages, caption):
        read=reading_time(caption,_PACES[self.audience]) if caption else 0
        result=0
        if "result" in stages or "after" in stages:
            result={"beginner":1.5,"intermediate":1.0,"advanced":.65}[self.audience]
        return read,result

    def _review(self, edits, timing, captions, evidence):
        expected=[row["stage"] for row in self.outline()]
        issues=[]
        observed=[]
        first={}
        verified=False

        def flag(code, message, scene=None):
            issues.append(dict(code=code,scene=scene,message=message))

        for i,(edit,row) in enumerate(zip(edits,timing,strict=True),1):
            stages=labels(self,edit.get("stage"))
            proof=evidence.get(str(edit["scene"]))
            observed.append(dict(scene=i,source=edit["scene"],stages=stages,evidence=proof))
            for stage in stages:
                first.setdefault(stage,i)
            if not stages:
                flag("untagged","Identify what this scene teaches.",i)
            if "result" in stages and proof:
                verified=True
            caption=plain(edit.get("caption","")).strip() if captions else ""
            if not caption and not row["speech_s"]:
                flag("unexplained","Add visible instructions or spoken narration.",i)
            reading,minimum=self._budget(stages,edit["caption"] if caption else "")
            if caption and row["final_s"]+.05<reading:
                flag("rushed","Leave more time to read the caption.",i)
            settled=edit.get("geometry",{}).get("settled_at")
            if settled is not None and minimum:
                if row["final_s"]-settled/float(edit.get("speed",1))+.05<minimum:
                    flag("short_result","Hold the visible result a little longer.",i)
        if self.explain_why and any(row['speech_s'] for row in timing):
            implementation=next((r['scene'] for r in observed
                                 if {'build','solution','type','step','fix'} & set(r['stages'])),None)
            if implementation and not any('why' in r['stages'] and timing[r['scene']-1]['speech_s']
                                          for r in observed[:implementation-1]):
                flag('spoken_motivation','Explain the need aloud before the first implementation step.',implementation)
        previous=0
        for stage in expected:
            if stage not in first:
                flag("missing_"+stage,_PROMPTS[stage])
            elif first[stage]<previous:
                flag("out_of_order",f"Move {stage} after the earlier lesson stages.",first[stage])
            else:
                previous=first[stage]
        if self.verify_result and "result" in first and not verified:
            flag("unverified_result","Select the actual output or check it with expect_text.",first["result"])
        seconds=max((r.get("start",0)+r["final_s"] for r in timing),default=0)
        if self.duration and abs(seconds-self.duration)>.15*self.duration:
            flag("duration","Adjust the scope or narration to fit the requested duration.")
        for i,row in enumerate(timing,1):
            if row.get("cue_s") is not None and abs(row["voice_start_s"]+row["cue_s"]-row["selection_s"])>.1:
                flag("alignment","Allow more time for the spoken cue.",i)
        codes={i["code"] for i in issues}
        scores=dict(coverage=round(100*len(first.keys() & set(expected))/len(expected)),
                    order=100*int("out_of_order" not in codes),
                    explanation=round(100*(1-sum(i["code"]=="unexplained" for i in issues)/max(1,len(edits)))),
                    pacing=100*int(not codes.intersection({"duration","rushed","short_result"})),
                    verification=100*int(verified or not self.verify_result),
                    alignment=100*int("alignment" not in codes),
                    sources=round(100*sum(bool(e.get("sources")) for e in edits)/max(1,len(edits))))
        return dict(scores=scores,recommendations=list(dict.fromkeys(i["message"] for i in issues)),
                    approach=self.approach,audience=self.audience,expected=expected,
                    observed=observed,issues=issues,needs_review=bool(issues))


def labels(teaching, stage):
    if stage is None:
        return []
    if teaching is None:
        raise ValueError("Pass teaching=Teaching() to label lesson stages")
    if isinstance(stage,str):
        stage=[stage]
    if not isinstance(stage,(list,tuple)) or not stage or any(
            not isinstance(s,str) or s not in _PROMPTS for s in stage):
        raise ValueError("Use a teaching stage from " + ", ".join(_PROMPTS))
    return list(dict.fromkeys(stage))
