"""Post-hoc force audit of the lab task. Never modifies a trial or a score.

Compares the recorded judge fields with a reconstruction from archived taxels.
Requires the extracted lab archives. The kit is optional for the reference check.
"""
from itertools import groupby
from pathlib import Path
import argparse,io,json,zipfile
import numpy as np
from check_public import ROOT,SITE,obj,csvrows,sha
from diagnostics import write

def segments(u):
    return [(int(k),len(list(v))) for k,v in groupby(u)]
def reference(kit):
    f=kit/'reference/replay/supplement.npz'
    h=sha(f)
    assert h=='b8dbb8f84ed9ee1c733d0e832dd354d7e8408639c31d4c0beb097c2065eb82b3'
    with np.load(f) as z:cmd=z['lab_321_0']
    assert cmd.shape==(514,7) and set(cmd[:,-1])=={-1,0,1}
    print('lab_321_0 u7 (command, n)',segments(cmd[:,-1]))

def audit(e):
    k=e['id'];p=ROOT/'work/runs'/k/'raw.zip'
    assert sha(p)==e['raw_sha']
    with zipfile.ZipFile(p) as z:
        judge=json.loads(z.read('terminal.json'))
        assert int(e['success'])==judge['success']
        with np.load(io.BytesIO(z.read('contact-raw.npz'))) as f:
            force=f['force_N'];tick=f['tick']
        u=[r['request']['actions'][0][6] for r in map(json.loads,z.read('requests.jsonl').splitlines()) if r['request']['op']=='move']
    assert len(u)==int(e['n']) and set(u)<={-1.,1.}
    assert np.array_equal(tick,np.arange(25*len(u)+1))
    assert force.shape==(len(tick),2,77,3)
    # The kit samples the pad z-sums every fifth tick after reset. A partial
    # 20-sample window is divided by 20, including the missing initial zeros.
    samples=force[5::5,:,:,2].sum(axis=2).max(axis=1)
    means=np.convolve(samples,np.ones(20)/20)[:len(samples)] if len(samples) else np.array([0.])
    peak=float(means.max());crossings=np.flatnonzero(means>12)
    first=int(crossings[0])+1 if len(crossings) else None
    ready=judge.get('first_ready_s')
    if 'peak_200ms_N' in judge:
        assert abs(peak-judge['peak_200ms_N'])<=.00051,(k,peak,judge['peak_200ms_N'])
        assert judge['sustained_ok']==int(first is None)
    row=(first+4)//5 if first else None
    return dict(id=k,arm=e['arm'],rep=e['rep'],n=len(u),success=int(e['success']),close_rows=u.count(1),
                open_rows=u.count(-1),neutral_rows=u.count(0),gripper_segments=json.dumps(segments(u),separators=(',',':')),
                max_200ms_N=round(peak,5),first_above_12_s=first/100 if first else None,
                first_above_12_row=row,u7_at_crossing=u[row-1] if row else None,
                first_ready_s=round(ready,5) if ready is not None else None,
                before_ready=int(first/100<ready) if first and ready is not None else None,
                sustained_ok=judge.get('sustained_ok'),endpoint_ok=judge.get('endpoint_ok'))

def build(phase=None):
    for name,ds in obj(SITE/'study.json')['datasets'].items():
        if phase and phase!=name:continue
        folder=SITE/'tables'/name
        rows=[audit(r) for r in csvrows(folder/'episodes.csv') if r['task']=='lab']
        if ds['summary']['complete']:assert len(rows)==(12 if name=='calibration' else 40)
        write(folder/'lab_force.csv',rows)
        print(name,'lab records',len(rows),'first exceeded before readiness',sum(t['before_ready']==1 for t in rows),
              'exceeded 12 N',sum(bool(t['first_above_12_row']) for t in rows),
              'neutral rows',sum(t['neutral_rows'] for t in rows))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--kit',type=Path)
    ap.add_argument('--phase',choices=('calibration','main'))
    opts=ap.parse_args()
    if opts.kit:reference(opts.kit)
    build(opts.phase)
