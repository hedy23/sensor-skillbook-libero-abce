"""Freeze the matched 18 x 10 x 4 design before the first policy decision."""
from pathlib import Path
from fractions import Fraction
from statistics import median
from collections import Counter, defaultdict
import hashlib, random, math, os, json, csv

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work'
ARMS='ABCE'
MULT=['0.8','1.0','1.25','1.5']
TASKS={
'S1':('Spatial','탁자 중앙의 그릇 옮기기'),'S2':('Spatial','위 서랍의 그릇 옮기기'),
'O1':('Object','수프 캔 담기'),'O2':('Object','크림치즈 담기'),
'G1':('Goal','가운데 서랍 열기'),'G2':('Goal','접시 밀기'),'G3':('Goal','스토브 켜기'),'G4':('Goal','와인병 거치하기'),
'K1':('LIBERO-90','전자레인지 문 열기'),'K2':('LIBERO-90','정리함에 책 넣기'),
'L1':('Long','스토브 켜고 모카포트 올리기'),'L2':('Long','그릇 넣고 서랍 닫기'),
'T1':('위치 대조','앞 그릇 옮기기'),'T2':('위치 대조','가운데 그릇 옮기기'),'T3':('위치 대조','뒤 그릇 옮기기'),
'Heat':('온도 대조','따뜻한 그릇 찾기'),'lab':('실험대','시료 선택 및 가열 종료 판정'),'M3L':('정밀 삽입','핀 끼우기')}
CHANNELS=['look_left','look_right','look_wrist','measure_depth','sense_heat','feel_contact','listen']
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def save(p,obj):
    import time
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    t=p.with_suffix('.'+str(os.getpid())+'.tmp')
    t.write_text(compact(obj)+'\n',encoding='utf-8')
    for _ in range(30):
        try: t.replace(p); return
        except PermissionError: time.sleep(.1)
    t.replace(p)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def caps(lengths):
    # Multiply first. No float rounding of the median or the threshold.
    return [math.ceil(Fraction(median(lengths))*Fraction(m)) for m in MULT]
def points(success,n,limits):return [int(bool(success) and n<=h) for h in limits]
def design(base):
    rng=random.Random(20270102)
    src=base/'reference/replay/records.csv'
    config=read(base/'benchmark.json')
    assert config['version']=='5.3.0'
    lengths=defaultdict(list)
    for r in csv.DictReader(src.read_text(encoding='utf-8-sig').splitlines()):
        key=r['group'] if r['group']!='LIBERO' else r['code']
        if key in TASKS:lengths[key].append(int(r['actions']))
    assert sorted(map(len,lengths.values()))==[1,1,3]+[10]*15
    meta={};cases={};plan=[]
    # Reuse layout IDs across the three position controls. Counterbalance arm order.
    positions=rng.sample(range(1,50),10)
    heat_layouts=rng.sample(range(1,50),4)
    heat=[(h,g) for h in heat_layouts[:3] for g in range(3)]+[(heat_layouts[3],rng.randrange(3))]
    rng.shuffle(heat)
    lab=[(s,g,k) for s,k in zip([1361,1362,1363,1364,1365],[2,3,4,5,4]) for g in [0,1]]
    rng.shuffle(lab)
    for j,(t,(category,ko)) in enumerate(TASKS.items()):
        profile=t if t in ('Heat','lab','M3L') else 'LIBERO'
        env=config['profiles'][profile]
        cap=caps(lengths[t])
        assert 0<cap[0]<cap[1]<cap[2]<cap[3]<=env['max_steps']
        meta[t]=dict(ko=ko,category=category,group=profile,geometry=env['default_geometry'],fixed=env['fixed_default'],
                     dt=env['control_dt_s'],lengths=lengths[t],median=median(lengths[t]),caps=cap)
        layouts=positions if t[0]=='T' else rng.sample(range(1,50),10)
        shifts=[0,1,2,3]*2+[j%4,(j+2)%4]
        rng.shuffle(shifts)
        for rep in range(10):
            if t=='lab':
                seed,goal,k=lab[rep];init=dict(seed=seed,goal=goal,endpoint=k)
            elif t=='Heat':init=dict(zip(('layout','goal'),heat[rep]))
            elif t=='M3L':init={'seed':72461+rep}
            else:init={'layout':layouts[rep]}
            q=shifts[rep]
            cases[t,rep]=dict(scene=f'{t}-{rep+1:02}',task=t,rep=rep+1,init=init,order=ARMS[q:]+ARMS[:q])
    for rep in range(10):
        sequence=list(TASKS);rng.shuffle(sequence)
        for t in sequence:
            c=cases[t,rep]
            for j,a in enumerate(c['order']):
                plan.append({**c,'id':c['scene']+'-'+a,'arm':a,'slot':j+1})
    assert len(plan)==len({p['id'] for p in plan})==720
    assert all(Counter(p['slot'] for p in plan if p['arm']==a)==Counter({q:45 for q in range(1,5)}) for a in ARMS)
    for t in TASKS:
        assert len({compact(p['init']) for p in plan if p['task']==t})==10
    return dict(version='5.3.0',reference=digest(src),kit='0142de2af7d308ae134cc6fe599a88040c50d5ab7ee8b0c4d84427437ece5568',
                model='gpt-6.3-astra',effort='ultra',quota_floor=40,seed=20270102,
                multipliers=MULT,rounding='ceil after multiplying',primary='1.25',tasks=meta,plan=plan)
if __name__=='__main__':
    import sys
    d=design(Path(sys.argv[1]) if len(sys.argv)>1 else WORK/'deps/Bench-Kit')
    out=ROOT/'data/protocol.json'
    if out.exists():assert read(out)==d
    else:save(out,d)
    for key,v in d['tasks'].items():
        print(key,v['median'],v['caps'])
        for j,h in enumerate(v['caps']):
            assert points(1,h,v['caps'])[j] and not points(1,h+1,v['caps'])[j]
            assert not any(points(0,h,v['caps']))
    print(len(d['plan']),digest(out))
