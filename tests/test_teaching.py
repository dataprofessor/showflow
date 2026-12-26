"""Teaching checks on plans, browser captures and offline re-edits."""
import json
from pathlib import Path
import tempfile
import unittest

from showflow import Agent, Recorder, Teaching
from showflow.teaching import labels


class TeachingTests(unittest.TestCase):
    def test_templates(self):
        for style, stage in [('problem-solving','problem'),('step-by-step','prerequisites'),
                             ('concept-first','concept'),('before-and-after','before'),
                             ('troubleshooting','diagnosis'),('quick-tip','tip')]:
            plan=Teaching(approach=style)
            sequence=[item['stage'] for item in plan.outline()]
            self.assertEqual(sequence[0],'context')
            self.assertIn(stage,sequence)
            self.assertEqual(sequence[-1],'result')
        plan=Teaching(approach='quick-tip',context=False,explain_why=False,verify_result=False)
        self.assertEqual([s['stage'] for s in plan.outline()],['tip','demonstration'])
        self.assertEqual(Agent(teaching=plan).plan('Show Python docs')['teaching'],plan.outline())

    def test_validation(self):
        for config in [dict(approach='unknown'),dict(audience='unknown'),dict(context='no')]:
            with self.assertRaises((ValueError,TypeError)):
                Teaching(**config)
        with self.assertRaises(ValueError):
            labels(None,'why')
        with self.assertRaises(ValueError):
            labels(Teaching(),'anything')

    def test_missing_and_rushed(self):
        plan=Teaching(approach='step-by-step')
        edits=[dict(scene=2,stage=['step'],caption='Install the library and open the browser.'),
               dict(scene=1,stage=['context'],caption=''),
               dict(scene=3,stage=['result'],caption='',geometry=dict(settled_at=.2))]
        timing=[dict(final_s=.3,speech_s=0)]*3
        result=plan._review(edits,timing,True,{})
        self.assertTrue(result['needs_review'])
        codes={issue['code'] for issue in result['issues']}
        self.assertTrue({'missing_prerequisites','missing_why','out_of_order','unexplained',
                         'rushed','short_result','unverified_result'}<=codes)
        self.assertNotIn('Install the library',json.dumps(result))
        self.assertGreater(plan._budget(['result'],'Read this'),
                           Teaching(audience='advanced')._budget(['result'],'Read this'))

    def test_real_export_and_reedit(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            with Recorder(d/'lesson',authenticity='fixture',resolution='1080p',fps=30,
                          captions=True,teaching=Teaching(),cursor_speed=2) as rec:
                rec.page.set_content('<h1>Count</h1><p>Three</p>')
                rec.show('Count',stage=('context','problem'),caption='Count the entries.')
                rec.show('Count',stage='why',caption='Manual counting is slow.')
                rec.show('Three',stage=('solution','demonstration'),caption='Read the total.')
                rec.show('Three',stage='result',caption='Check the total.')
                rec.expect_text('Three')
            stats=rec.export(d/'first.mp4',quality='draft')
            self.assertFalse(stats['teaching']['needs_review'],stats['teaching'])
            self.assertEqual(rec.report()['teaching'],stats['teaching'])
            self.assertEqual(stats['teaching']['observed'][-1]['evidence'],'text in viewport')
            timeline=json.loads((rec.project.root/'timeline.json').read_text())
            timeline[-1]['enabled']=False
            cut=d/'cut.json'
            cut.write_text(json.dumps(timeline))
            other=rec.project.export(d/'second.mp4',timeline=cut,quality='draft',captions=False)
            codes={i['code'] for i in other['teaching']['issues']}
            self.assertTrue({'missing_result','unexplained'}<=codes)


class BuildingTests(unittest.TestCase):
    def test_goal_and_profiles(self):
        intent="Build a CSV bar chart in Streamlit with VS Code"
        t=Teaching.dataprofessor(objective=intent,duration="2m")
        self.assertEqual(t.approach,"learn-by-building")
        self.assertAlmostEqual(sum(r["target_s"] for r in t.outline()),120,delta=.1)
        plan=Agent(teaching=t).plan(intent)
        self.assertEqual(len(plan["scenes"]),9)
        self.assertEqual(plan["scenes"][4]["cues"],["Day","Visits"])
        self.assertGreater(t.pause_for("prediction"),Teaching.quick_tip().pause_for("prediction"))
        code="chart = draw(data)"
        for audience,expected in zip(("beginner","intermediate","advanced"),("data","draw(data)",code)):
            self.assertEqual(Teaching(audience=audience).focus_code(code,"data"),expected)

    def test_reuse_requires_proof(self):
        from showflow.direction import direct
        edits=[dict(stage=["result"],scene=4,keystrokes=[1])]
        with self.assertRaises(ValueError):
            direct(edits,Teaching.workshop(),{})
        direct(edits,Teaching.workshop(),{"4":"text in viewport"})
        self.assertEqual([e["scene"] for e in edits],[4,4,4])
        self.assertNotIn("keystrokes",edits[0])
        self.assertEqual(edits[-1]["stage"],["recap","next"])

    def test_strict(self):
        t=Teaching(grounding="strict")
        ref=dict(url="https://docs.python.org/3/",query="Python",excerpt="Python docs",
                 checked="2026-01-02T00:00:00+00:00")
        t._check_sources([ref])
        for refs in ([],[dict(ref,url="https://docs.python.org.example.com")],
                     [dict(ref,excerpt="other")],[dict(ref,url="https://user@docs.python.org")]):
            with self.assertRaises(ValueError):
                t._check_sources(refs)

    def test_split_utterance(self):
        from showflow.voice_plan import Line,sequence,RATE
        line=Line(bytes(10*RATE),None,tuple(dict(text=w,start=t,end=t+.2)
                  for w,t in (("Day",.4),("Visits",3.5))))
        a,b=sequence(line,["day","visits"],[1,1.5],60)
        self.assertEqual(a.samples+b.samples,line.samples)
        self.assertAlmostEqual(a.offset+a.duration,a.cut/60,places=4)
        self.assertAlmostEqual(b.cue,1.5)
        with self.assertRaises(ValueError):
            sequence(line,["Visits","Day"],[1,1],60)
        with self.assertRaises(ValueError):
            sequence(line,["Day","Visits"],[1,4],60)

    def test_external_review_separate(self):
        lesson=Teaching(objective="Compare two ways to plot")
        self.assertEqual(lesson.approach,"comparison")
        report=dict(scores={"coverage":50})
        def reviewer(outline,copy):
            copy["scores"].clear()
            return outline[0]["stage"]
        result=lesson.assess(report,reviewer=reviewer)
        self.assertEqual(result["external_review"],"context")
        self.assertEqual(result["scores"],{"coverage":50})
        self.assertNotIn("external_review",report)

    def test_linked_browser_selections(self):
        from unittest.mock import patch
        from showflow.voice_plan import Line, RATE
        from showflow import voice_plan
        line=Line(bytes(14*RATE),None,tuple(dict(text=w,start=t,end=t+.2)
                  for w,t in (("Day",.4),("Visits",5.5))))
        with tempfile.TemporaryDirectory() as folder, patch.object(voice_plan,"prepare",return_value=line):
            d=Path(folder)
            with Recorder(d/"test",authenticity="fixture",teaching=Teaching(),
                          narration=True,word_timing=True,resolution="1080p",fps=30,cursor_speed=2) as rec:
                rec.page.set_content('<pre style="margin:200px;font-size:24px">x="Day", y="Visits"</pre>')
                rec.choreograph("Day and Visits",[("Day","Day"),("Visits","Visits")],
                                 target="pre",stage="result")
            self.assertEqual(rec.lines[1].samples+rec.lines[2].samples,line.samples)
            self.assertEqual(len(rec._proof),2)
