"""Replay archived native requests on a fresh kit instance. No policy or network."""
import os,sys,json,zipfile,io,hashlib,math
import numpy as np
from pathlib import Path
from protocol import ROOT,WORK,read,digest,points
from stages import load_stage
from runner import construct
def replay(folder):
    summary=read(folder/'summary.json')
    ep=summary['id'];d=load_stage(ep)
    case=next(c for c in d['plan'] if c['id']==ep)
    assert case==read(folder/'started.json')['case']
    cfg=d['tasks'][case['task']]
    assert digest(folder/'raw.zip')==summary['raw_sha']
    matched=0;packets=0;n=0
    with zipfile.ZipFile(folder/'raw.zip') as z,construct(case,cfg,None) as env:
        data=env.b.mj_data if case['task']=='M3L' else env.v.d
        with np.load(io.BytesIO(z.read('physics.npz'))) as f:states=f['qpos_qvel_ctrl']
        for raw in z.read('requests.jsonl').splitlines():
            step=json.loads(raw);req=step['request'];expected=step['response']
            pub,xs=env.handle(req)
            assert pub['id']==expected['id'] and pub['command']==expected['command']
            assert set(pub['sensors'])==set(expected['sensors'])==set(xs)
            assert pub['proprio']==expected['proprio'] and pub['simulation_s']==expected['simulation_s']
            assert pub.get('success')==expected.get('success') and pub.get('terminated')==expected.get('terminated')
            if req['op']=='move':n+=1
            assert n==step['n']
            if req['op'] in ('begin','move'):
                actual=np.hstack([data.qpos,data.qvel,data.ctrl])
                assert np.array_equal(actual,states[n]),f'physics mismatch on row {n}'
                matched+=1
            if xs:
                with np.load(io.BytesIO(z.read(expected['file']))) as archive:
                    for name,x in xs.items():
                        assert np.array_equal(x,archive[name]),f'packet mismatch on row {n} in {name}'
                        packets+=1
        assert matched==n+1==len(states) and n==summary['n']
        assert summary['wins']==points(pub['success'],n,cfg['caps'])
    print(json.dumps(dict(id=ep,native_commands=n,physics_snapshots=matched,channel_arrays=packets,
        success=pub['success'],exact=True)),flush=True)
if __name__=='__main__':
    episode=sys.argv[1]
    assert Path(episode).name==episode
    replay(WORK/'runs'/episode)
