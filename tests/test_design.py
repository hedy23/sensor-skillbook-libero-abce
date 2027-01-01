"""Unit tests use synthetic boundary cases. No robot or model runs."""
from pathlib import Path
import sys,unittest,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'report'))
from protocol import *
from stages import DATA,plans
from analysis import *
from session_policy import incremental
class DesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design=read(DATA/'protocol.json');cls.cal=read(DATA/'calibration.json')
    def test_rounding(self):
        self.assertEqual(caps([100,101]),[81,101,126,151])
        self.assertEqual(caps([116]),[93,116,145,174])
        self.assertEqual(caps([78,83,80]),[64,80,100,120])
        for k in [1,5,8,30,80,99,666]:
            limits=caps([k])
            for j,n in enumerate(limits):
                self.assertEqual(points(1,n,limits)[j],1)
                self.assertEqual(points(1,n+1,limits)[j],0)
                self.assertEqual(sum(points(0,n,limits)),0)
                self.assertEqual(points(1,n,limits),sorted(points(1,n,limits)))
    def test_plan(self):
        self.assertEqual(plans(self.design),self.cal)
        self.assertEqual(len(self.cal['plan']),216)
        self.assertEqual(len(self.design['plan']),720)
        self.assertEqual(len({p['id'] for p in self.design['plan']+self.cal['plan']}),936)
        for d in (self.cal,self.design):
            for pack in by(d['plan'],lambda c:c['scene']).values():
                self.assertEqual(len({compact(p['init']) for p in pack}),1)
                self.assertEqual(sorted(c['arm'] for c in pack),list(ARMS))
        def keys(d):
            return {(c['task'],c['init'].get('layout',c['init'].get('seed'))) for c in d['plan']}
        self.assertFalse(keys(self.design)&keys(self.cal))
        for a in ARMS:
            self.assertEqual(Counter(c['slot'] for c in self.design['plan'] if c['arm']==a),{i:45 for i in range(1,5)})
        self.assertEqual(sum(len(v['lengths']) for v in self.design['tasks'].values()),155)
        self.assertEqual(sum(sum(v['lengths']) for v in self.design['tasks'].values()),24302)
        for t,m in self.cal['tasks'].items():
            self.assertLessEqual(caps([m['pilot_max']])[-1],300 if t=='M3L' else 1000)
    def test_seal_logic(self):
        trials=[dict(c,n=66+c['rep'],success=0) for c in self.cal['plan']]
        result=calibrate(trials,self.cal)
        self.assertTrue(all(r['source']=='external' and r['few_successes'] for r in result))
        for r in trials:r['success']=int(r['arm']=='B')
        result=calibrate(trials,self.cal)
        self.assertTrue(all(r['source']=='calibration' and not r['few_successes'] and r['median']==68 for r in result))
        for r in trials:r['success']=int(r['arm']=='B' and r['rep']==1)
        result=calibrate(trials,self.cal)
        self.assertTrue(all(r['few_successes'] and r['median']==67 for r in result))
    def test_increment(self):
        data=compact({'discard':'older','latest_observation':{'sensors':{'camera':{'attachment':2}}}})
        wire,imgs=incremental(data,['old','new'])
        self.assertEqual(imgs,['new'])
        self.assertEqual(wire,'{"latest_observation":{"sensors":{"camera":{"attachment":1}}}}')
    def test_statistics(self):
        self.assertEqual(exact_sign_p([0,0]),1.)
        self.assertEqual(exact_sign_p([1]*4),.125)
        self.assertEqual(exact_sign_p([1,-1]),1.)
        self.assertEqual(exact_sign_p([2,-1,1]),.75)
        np.testing.assert_allclose(holm([.03,.001,.22,.02]),[.06,.004,.22,.06])
        rows=[dict(c,init_sha=c['scene'],n=100,model_s=1,raw_bytes=1,input_tokens=23,
             caps=[85,95,120,155],wins=[0,0,int(c['arm']=='A'),1]) for c in self.design['plan']]
        p=pairs(rows)
        self.assertEqual(len(p),24)
        self.assertEqual(p[12]['difference_pp'],100)
        self.assertEqual(p[12]['ci_low'],100)
        self.assertEqual(p[12]['n'],180)
        self.assertLess(p[12]['clusters'],180)
        self.assertEqual(p[12]['left_only'],180)
        self.assertEqual(p[-1]['both'],180)
        self.assertIsNone(p[-1]['p_holm'])
        self.assertEqual(p[17]['p_holm'],1)
    def test_frozen_sources(self):
        v=read(DATA/'implementation.json')
        ops=read(DATA/'maintenance.json')
        for k,h in v['files'].items():
            if k in ops['changes']:
                self.assertEqual(ops['changes'][k]['old'],h)
                h=ops['changes'][k]['new']
            self.assertEqual(digest(ROOT/'report'/k),h)
        self.assertEqual(digest(ROOT/'report/admit.py'),ops['admission'])
if __name__=='__main__':unittest.main()
