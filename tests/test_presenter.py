from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from showflow.camera import tracking_edit,plan_shots,project
from showflow.presenter import infer,prepare_edits,verify_saved


class Presenter(unittest.TestCase):
    def test_semantics(self):
        lines=['st.bar_chart(', '    visits, x="Day", y="Visits",', '    sort=False,', ')']
        def selection(caption,start):
            return infer(dict(caption=caption),lines[start:]).get('highlight')
        self.assertEqual(selection('The entire `st.bar_chart` call',0),'\n'.join(lines))
        self.assertEqual(selection('Show the `sort` argument',2),'sort=False')
        self.assertEqual(selection('The value of `sort`',2),'False')
        self.assertEqual(selection('Map `x` and `y`',1),'x="Day", y="Visits"')
        self.assertIsNone(selection('Map `x` and `z`',1))
        self.assertIsNone(selection('No reference',1))
        self.assertEqual(infer(dict(caption='Show `sort`',highlight=False),lines)['highlight'],False)

    def test_saved(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'app.py'
            p.write_text('color="blue"')
            edit=dict(action='hover',surface='editor',highlight='orange',replace_with='blue')
            path,final=prepare_edits(p,[edit])
            self.assertEqual(p.read_text(),'color="orange"')
            self.assertEqual(edit['_saved_bytes'],final)
            path.write_bytes(final)
            verify_saved(path,final)
            for bad in [[dict(edit,highlight=False)], [dict(edit,replace_with='missing')], [dict(launch=True),edit]]:
                with self.assertRaises(ValueError):
                    prepare_edits(p,bad)
                self.assertEqual(p.read_bytes(),final)

    def test_framing(self):
        meta=dict(box=[.8,.25,.08,.03],context=[.3,.25,.63,.03],action='code_selection',role='code')
        def shot(**flags):
            return tracking_edit(dict(geometry=dict(meta,**flags)),[],60,dict(width=3840,height=2160))
        self.assertEqual(shot(sidebar_resize=True)['camera'],1)
        edit=shot()
        self.assertGreater(edit['camera'],1)
        scene=plan_shots([edit],[210],60)[1]
        for frame in range(210):
            x,y,w,h=project(meta['context'],scene,frame)
            self.assertGreaterEqual(x,0)
            self.assertLessEqual(x+w,1)
        self.assertGreater(shot(context=[.3,.25,.1,.03])['camera'],edit['camera'])

    def test_nested_parameter(self):
        line='plot(data, color=rgb(10, 20, 30), sort=False)'
        step=infer(dict(caption='Show the value of `color`'),[line])
        self.assertEqual(step['highlight'],'rgb(10, 20, 30)')

    def test_multiple_edits(self):
        with TemporaryDirectory() as d:
            path=Path(d)/'app.py'
            path.write_text('plot(color="blue", height=300)')
            steps=[dict(action='hover',surface='editor',highlight=old,replace_with=new)
                   for old,new in [('red','blue'),('200','300')]]
            _,final=prepare_edits(path,steps)
            self.assertEqual(path.read_text(),'plot(color="red", height=200)')
            self.assertEqual(steps[0]['_saved_bytes'],b'plot(color="blue", height=200)')
            self.assertEqual(steps[1]['_saved_bytes'],final)
