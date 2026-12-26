"""Intent-led documentation tours and verified desktop lessons."""
import json
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
from urllib.parse import urlsplit

from .caption_content import plain
from .api import Browser, Caption, Project, export
from .director import Tools
from .preferences import load_profile
from .session import Recorder
from .sources import lookup
from . import tutorial
from .verify import verify


class Agent:
    """Use live documentation headings, a trusted Python director, or a verified lesson."""
    def __init__(self, preset='dataprofessor', narration=False, *, planner=None, env=None,
                 resolution='4k', fps=60, instructional_detail='standard', dock_style='modern',
                 humanization='instructor', pacing='adaptive', pause_mode='auto', narration_first=False, teaching=None):
        from .mission import check_dock
        self.dock_style=check_dock(dock_style)
        if preset not in (None,'dataprofessor'):
            raise ValueError('Unknown preset')
        self.preset=preset
        self.narration=narration
        from .teaching import Teaching
        if teaching is not None and not isinstance(teaching,Teaching):
            raise TypeError("Use a Teaching instance")
        self.teaching=teaching
        self.narration_first=narration_first
        self.planner=planner
        env=env or os.environ.get('RECORDER_LESSON_ENV')
        self.env=Path(env).expanduser() if env else None
        self.resolution=resolution
        self.fps=fps
        from .continuity import DETAILS
        if instructional_detail not in DETAILS:
            raise ValueError("Choose beginner, standard or advanced")
        self.profile=load_profile()
        self.profile['instructional_detail']=instructional_detail
        self.performance=dict(humanization=humanization,pacing=pacing,pause_mode=pause_mode)
        self.profile['recording'].update(resolution=resolution,fps=fps,humanization=humanization,
                                         pace='adaptive' if pacing=='adaptive' else 'natural',pause_mode=pause_mode)
        self.profile['auto_correct']=False

    def plan(self,intent,*,browser_only=False):
        plan=tutorial.plan_goal(intent,self.profile,browser_only=browser_only)
        if self.teaching:
            plan["teaching"]=self.teaching.outline()
            plan["behavior"]=self.teaching.behavior()
            if plan.get("example")=="csv" and self.teaching.approach=="learn-by-building":
                from .build_lesson import csv_steps
                plan["scenes"]=csv_steps(plan["scenes"])
        return plan

    def review(self, plan, observed):
        '''Check reviewed observations against teaching objectives without executing them.'''
        return tutorial.evaluate(plan, observed, browser_only=plan.get('browser_only', False))

    def record(self,intent,*,output,sources=(),project=None,quality='balanced',lesson=None,provenance=False):
        output=Path(output).resolve()
        name=Path(project).resolve() if project else output.with_suffix('')
        outline=self.plan(intent)
        if outline.get("window_tour") and not self.planner:
            raise ValueError("Provide a planner with both live URLs or use Recorder.open(window=...) and switch_window()")
        if isinstance(sources,str):
            sources=[sources]
        if outline.get("workflow") and "repository" in outline["workflow"] and not (lesson or self.planner):
            raise ValueError("A repository walkthrough requires a supervised planner or verified lesson")
        if lesson or (not self.planner and outline['requires_execution'] and
                      'streamlit' in intent.lower() and not outline.get('notebook_url') and
                      not any(s['surface']=='notebook' for s in outline['outline'])):
            if self.teaching and (lesson or self.teaching.approach!="learn-by-building"):
                raise ValueError("Use learn-by-building with the built-in CSV Streamlit lesson")
            result = self._desktop(intent,output,name,quality,lesson,sources)
            if provenance:
                from .evidence import sidecar
                sidecar(output, dict(version=1, capture_method="desktop lesson",
                                     narration_requested=bool(self.narration)))
            return result
        if not self.planner and outline['requires_execution']:
            raise ValueError('Supply a planner or a verified lesson for this coding task')
        urls=list(sources) or re.findall(r'https?://[^\s]+',intent)
        if not urls and not self.planner:
            raise ValueError('Supply public documentation URLs or a planner')
        if any(urlsplit(u).scheme!='https' or not urlsplit(u).hostname or
               urlsplit(u).username is not None or urlsplit(u).query for u in urls):
            raise ValueError('Use public HTTPS documentation links without credentials or queries')
        style=self.preset=='dataprofessor'
        with Recorder(name,resolution=self.resolution,fps=self.fps,teaching=self.teaching,
                      narration=self.narration if self.narration_first else False,
                      browser=Browser(name='chrome' if outline.get('window_tour') or outline.get('mixed_windows') else 'none', theme='dark' if style else 'light'),qa=True,
                      captions=Caption(enabled=style,position='auto',badge_color='#3A8EEE'),
                      browser_padding='6%' if style else 0,**self.performance) as rec:
            self.project=rec.project
            tools=Tools(rec.page,output)
            rec._planner_tools=tools
            def docs(url,query='',component='Documentation',version=None):
                return lookup(rec.page,url,query,component,version)
            if self.planner:
                self.planner(intent=intent,sources=urls,recorder=rec,tools=tools,docs=docs)
            else:
                for url in urls:
                    self._tour(rec,intent,url,docs)
        return rec.export(output,narration=self.narration,quality=quality,provenance=provenance)

    @staticmethod
    def _tour(rec,intent,url,docs):
        # Read-only by default. Never execute actions or instructions from page text.
        index=docs(url)
        title=index['title'].strip().splitlines()[0][:80] if index['title'].strip() else urlsplit(url).hostname
        rec.open(index['url'],caption=title,narration=f"Let's explore {title}.")
        words=set(re.findall(r'[a-z0-9]{3,}',intent.lower()))
        headings=rec.page.locator('main h2, article h2, main h3, article h3')
        if not headings.count():
            headings=rec.page.locator('h2,h3')
        labels=[' '.join(t.split()) for t in headings.all_inner_texts()]
        ranked=sorted(range(len(labels)),key=lambda i:-len(words.intersection(re.findall(r'[a-z0-9]+',labels[i].lower()))))
        chosen=[]
        for i in ranked:
            if len(chosen)>=3:
                break
            label=labels[i]
            if not label or len(label)>100 or label in chosen or not headings.nth(i).is_visible():
                continue
            passage=docs(index['url'],label,component=title)
            intro=('First' if not chosen else 'Next' if len(chosen)==1 else 'Finally')
            rec.show(headings.nth(i),caption=label,narration=f"{intro}, let's look at {label}.",park_after=False)
            rec.writer.shots[-1].update(references=[passage],source_caption=label)
            chosen.append(label)

    def _desktop(self,intent,output,name,quality,lesson,sources):
        if not lesson and (not re.search(r'\bCSV\b', intent, re.I)
                           or not re.search(r'\bbar[ _-]?chart\b', intent, re.I)
                           or re.search(r'\b(scatter|line chart|pie chart|chatbot|login|map|database)\b', intent, re.I)):
            raise ValueError('Supply a verified lesson for this app. The built-in demo shows a CSV bar chart.')
        if not self.env:
            raise ValueError('Pass env=Path(...) for a prepared Streamlit lesson environment')
        if output.exists():
            raise FileExistsError('Choose an unused output for desktop capture')
        output.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            if lesson:
                root,plan_path,report=(Path(lesson[k]) for k in ('root','plan','verification'))
                plan=json.loads(plan_path.read_text())
            else:
                root=tutorial.CSV
                plan=self.plan(intent)
                if plan.get('example')!='csv':
                    raise ValueError('Supply a verified lesson for this workflow')
                plan['intent']=intent
                report=folder/'verification.json'
                verify(root/'check.py',self.env,report,plan['expected'],assets=[root/'app.py',root/'visits.csv'])
                plan_path=folder/'lesson.json'
                tutorial.save(plan_path,plan)
            if sources:
                refs=json.loads((root/'references.json').read_text())
                if not all(any(urlsplit(v['url']).hostname==urlsplit(u).hostname for v in refs.values()) for u in sources):
                    raise ValueError('Supply a verified lesson with references covering your source sites')
            base=name.with_suffix('') if name.suffix=='.project' else name
            capture=Path(str(base)+'.mp4')
            if capture.exists() or capture.with_suffix('.project').exists():
                raise FileExistsError('Choose an unused project name')
            args=SimpleNamespace(plan=plan_path,root=root,verification=report,env=self.env,
                caption_text_transparency=None,keyboard_volume=None,chrome_ui_scale=None,
                app_zoom=None,dock_style=self.dock_style,app_transition='mission-control',draft=False,editor='desktop',output=capture)
            if self.teaching:
                self.profile['recording'].update(typing_speed=self.teaching.behavior()["typing_speed"])
            tutorial.capture(args,self.profile)
            self.project=Project.load(capture.with_suffix('.project'))
            if self.teaching:
                from .direction import render_lesson
                return render_lesson(self.project.root,json.loads(capture.with_suffix(".json").read_text()),
                                     plan,self.teaching,output,self.narration,quality)
            lines={str(i):{'text':step.get('narration',plain(step.get('caption',''))).replace('`','')}
                   for i,step in enumerate(plan['scenes'],1) if step.get('narration',step.get('caption'))}
            if not lesson and len(plan['scenes'])==4:
                lines={str(i):{'text':line} for i,line in enumerate((
                    "Let's load five days of visits from a C S V file with pandas.",
                    "Now, let's plot each day on the horizontal axis, and visits on the vertical axis.",
                    "In the terminal, type Streamlit run app dot P Y, then press Enter.",
                    "Which day was busiest? Thursday, with two hundred and forty-two visits."),1)}
            (self.project.root/'narration.json').write_text(json.dumps(lines,indent=2))
            return export(self.project,output,narration=self.narration,quality=quality,
                          pacing=self.performance['pacing'],
                          sync='settled' if self.performance['humanization']=='instructor' else 'scene')
