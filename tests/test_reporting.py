"""Reporting boundaries, independent of any robot or model."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'report'))
from diagnostics import lab_row,result
from force_audit import segments

class ReportingTests(unittest.TestCase):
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

if __name__=='__main__':unittest.main()
