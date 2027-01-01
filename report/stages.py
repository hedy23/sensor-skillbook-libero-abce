"""The calibration plan and main-scoring rule are sealed before any decision."""
from protocol import *
from copy import deepcopy
DATA=ROOT/'data'

def plans(d):
    rand=random.Random(2150401)
    tasks=deepcopy(d['tasks']);main=d['plan']
    pilot=[];table={}
    # For matched position controls, avoid all main T and Heat layouts.
    unused=set(range(1,50))-{c['init']['layout'] for c in main if c['task'] in ('T1','T2','T3','Heat')}
    poses=rand.sample(sorted(unused),6)
    for j,(t,desc) in enumerate(tasks.items()):
        max_rows=300 if t=='M3L' else 1000
        desc['external_caps']=desc.pop('caps')
        # A success fits under every subsequent multiplier, even after rounding.
        ceiling=min(max_rows*2//3,math.ceil(2*desc['median']))
        desc['pilot_max']=ceiling
        desc['caps']=[ceiling]*4   # repeated as internal storage only. One endpoint for calibration.
        if t=='lab':inits=[dict(seed=s,goal=g,endpoint=k) for s,g,k in [(9432,0,3),(9433,1,5),(9434,1,2)]]
        elif t=='M3L':inits=[dict(seed=84410+k) for k in range(3)]
        elif t=='Heat':inits=[dict(layout=h,goal=g) for g,h in enumerate(poses[3:])]
        elif t[0]=='T':inits=[dict(layout=h) for h in poses[:3]]
        else:
            excluded={c['init']['layout'] for c in main if c['task']==t}
            inits=[dict(layout=h) for h in rand.sample(sorted(set(range(1,50))-excluded),3)]
        unique=lambda init:init.get('seed',init.get('layout'))
        assert not set(map(unique,inits))&{unique(c['init']) for c in main if c['task']==t}
        assert len(set(map(unique,inits)))==3
        shifts=[(j+s)%4 for s in range(3)];rand.shuffle(shifts)
        for k,init in enumerate(inits):
            rot=shifts[k];scene=f'{t}-P{k+1:02d}'
            order=ARMS[rot:]+ARMS[:rot]
            table[t,k]=[dict(scene=scene,task=t,rep=k+1,init=init,order=order,id=scene+'-'+a,arm=a,slot=i+1) for i,a in enumerate(order)]
    for k in range(3):
        seq=list(tasks);rand.shuffle(seq)
        for t in seq:pilot.extend(table[t,k])
    assert len({c['id'] for c in pilot+main})==936
    return dict(phase='calibration',seed=2150401,tasks=tasks,plan=pilot,
                selection='Per task median of all successful calibration lengths. Flag n<3. If n=0 use external median. Apply ceil after each multiplication.',
                pilot_limit='min(ceil(2 x external median), floor(2 x simulator limit / 3))',
                main_design_sha256=digest(DATA/'protocol.json'))

def seal(which,d):
    p=DATA/(which+'.json')
    if p.exists():assert read(p)==d
    else:save(p,d)
    return digest(p)

def freeze():
    d=read(DATA/'protocol.json');p=read(DATA/'calibration.json')
    assert plans(d)==p
    obs=[read(WORK/'runs'/c['id']/'summary.json') for c in p['plan']]
    assert len(obs)==216 and [r['id'] for r in obs]==[c['id'] for c in p['plan']]
    checks={}
    for r in obs:
        assert checks.setdefault(r['scene'],r['init_sha'])==r['init_sha']
    assert len(checks)==54
    for t,c in d['tasks'].items():
        r=[x for x in obs if x['task']==t]
        assert len(r)==12 and all(x['n']<=p['tasks'][t]['pilot_max'] for x in r)
        ok=[x['n'] for x in r if x['success']==1]
        assert all(x>0 for x in ok)
        v=ok or c['lengths']
        c.update(external_median=c['median'],external_caps=c['caps'],calibration_success_lengths=ok,basis='calibration' if ok else 'external',
                 few_successes=len(ok)<3,median=median(v),caps=caps(v))
        assert c['caps'][-1]<=(300 if t=='M3L' else 1000)
    d.update(phase='main',calibration_sha256=digest(DATA/'calibration.json'))
    return seal('main',d)

def load_stage(episode):
    return read(DATA/('calibration.json' if '-P' in episode else 'main.json'))
if __name__=='__main__':
    import sys
    if '--freeze' in sys.argv:print(freeze())
    else:
        d=plans(read(DATA/'protocol.json'))
        print(len(d['plan']),d['plan'][0],seal('calibration',d))
