"""Reporting boundaries, independent of any robot or model."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'report'))
from diagnostics import lab_row,result,response_counts,write,recoveries,scene_counts
from tempfile import TemporaryDirectory
from force_audit import segments

class ReportingTests(unittest.TestCase):
    def test_mixed_scenes(self):
        records={str(n)+a:dict(scene=n,arm=a,
                 **{'success_'+k:int(i<n) for k in ('0.8','1.0','1.25','1.5')})
                 for n in range(5) for i,a in enumerate('ABCE')}
        rows=scene_counts(records)
        self.assertEqual(len(rows),4)
        self.assertEqual([(r['none'],r['mixed'],r['all_four']) for r in rows],[(1,3,1)]*4)
        del records['2A']
        with self.assertRaises(AssertionError):scene_counts(records)

    def test_real_cap_and_selected_limit(self):
        e={'limit_1.5':'150','success':'1','stop':'finish','n':'125'}
        self.assertEqual(result(e,125),'within_limit')
        self.assertEqual(result(e,124),'later_success')
        e.update(success='0')
        self.assertEqual(result(e,125),'finish_failed_before_cap')
        e.update(n='150')
        self.assertEqual(result(e,125),'finish_failed_at_cap')
        e.update(stop='give_up')
        self.assertEqual(result(e,125),'give_up')
        e.update(stop='five_consecutive_invalid')
        self.assertEqual(result(e,125),'five_consecutive_invalid')
    def test_gripper_segments(self):
        self.assertEqual(segments([]),[])
        self.assertEqual(segments([-1,-1,1,1,0,0,0,-1]),[(-1,2),(1,2),(0,3),(-1,1)])
    def test_response_boundary(self):
        logs=[];trials={}
        for count in (48,49):
            key='example'+str(count)
            for j in range(1,count+1):
                op='finish' if j==count else 'move' if j==7 else 'observe'
                logs.append(dict(id=key,turn=j,op=op,error=False,executed=50 if op=='move' else 0))
            trials[key]={'task':'O1','rep':1,'arm':'C','turns':count,'n':50,'observe':count-2,'moves':1,
                         'success_1.25':1,'success_1.5':1,'stop':'finish'}
        with TemporaryDirectory() as t:
            root=Path(t)
            write(root/'calls.csv',logs)
            r,s=response_counts(root,trials)
        self.assertEqual([r['over_48'],s['over_48']],[0,1])
        self.assertEqual([r['first_finish'],s['first_finish'],s['later_finish']],[1,0,1])
        self.assertEqual([s['first_steps'],s['first_move'],s['first_observe']],[50,1,47])
    def test_lab_fields_are_distinct(self):
        e=dict(id='example',arm='C',rep=1,init='{"endpoint":4}',success='0')
        t=dict(steps=[dict(op='finish',estimate=4,error=False)],
               judge=dict(success=0,actual_doses=5,endpoint_ok=1,exact=1,sustained_ok=0))
        r=lab_row(e,t)
        self.assertEqual((r['estimate'],r['endpoint_ok'],r['sustained_ok'],r['success']),(4,1,0,'0'))
        t['judge'].update(actual_doses=4,endpoint_ok=0)
        self.assertEqual(lab_row(e,t)['endpoint_ok'],0)
        t['steps'][0].update(op='give_up',estimate=None)
        t['judge'].update(exact=0)
        self.assertIsNone(lab_row(e,t)['estimate'])
    def test_exclude_whole_recovered_scene(self):
        records={};logs=[]
        for scene in ('first','second'):
            for arm in 'ABCE':
                key=scene+arm
                lost=key=='firstC'
                records[key]=dict(scene=scene,arm=arm,context_restarts=int(lost),**{'limit_1.25':30},
                    **{'success_'+m:int(not lost) for m in ('0.8','1.0','1.25','1.5')})
                for j in [1,2]:
                    logs.append(dict(id=key,turn=j,block_turn=1 if lost else j,started='sample',sim_before=31 if j==2 else 0))
        with TemporaryDirectory() as d:
            root=Path(d);write(root/'calls.csv',logs)
            interruptions,table=recoveries(root,records)
        self.assertEqual(len(interruptions),1)
        self.assertEqual(interruptions[0]['past_primary'],1)
        self.assertEqual([r['n'] for r in table],[1,1,1,1])
        self.assertEqual([r['success_1.25'] for r in table],[1,1,1,1])

if __name__=='__main__':unittest.main()
