"""Check the published data with the Python standard library alone.

Run from a clean checkout without the simulator, credentials or raw bundles.
The raw files can additionally be checked by verify.py and replay.sh.
"""
from pathlib import Path
from statistics import median
from fractions import Fraction
from math import ceil,isfinite
from collections import Counter,defaultdict
import argparse,csv,hashlib,json

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/'docs'
ARMS='ABCE'
MULT=('0.8','1.0','1.25','1.5')
def obj(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def csvrows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def unique(rows,key='id'):
    out={}
    for r in rows:
        assert r[key] not in out,r[key]
        out[r[key]]=r
    return out

def check_limits(episodes,base,main):
    assert len(episodes)==216 and len(main['plan'])==720
    budgets=unique(csvrows(SITE/'tables/calibration/budgets.csv'),'task')
    assert set(budgets)==set(main['tasks'])==set(base['tasks']) and len(budgets)==18
    for task,z in main['tasks'].items():
        r=budgets[task];group=[ep for ep in episodes.values() if ep['task']==task]
        assert len(group)==12
        sizes=[int(x['n']) for x in group if int(x['success'])]
        assert len(sizes)==int(r['calibration_success'])
        m=median(sizes or base['tasks'][task]['lengths'])
        assert m==float(r['median'])==z['median']
        assert z['basis']==r['source']==('calibration' if sizes else 'external')
        assert z['few_successes']==(len(sizes)<3)
        assert z['caps']==[int(r['limit_'+k]) for k in MULT]==[ceil(Fraction(m)*Fraction(k)) for k in MULT]
        for a in ARMS:assert int(r['n_'+a])==sum(int(e['success']) for e in group if e['arm']==a)
    print('checked all 18 reference lengths and 72 shared integer limits')

def check_phase(name,section,partial,assetdir=None):
    main=name=='main'
    cfg=obj(ROOT/'data'/(name+'.json'))
    plan=unique(cfg['plan'])
    folder=SITE/'tables'/name
    stat=obj(folder/'audit.json')
    assert stat==section['summary']
    cards=unique(section['runs'])
    ep=unique(csvrows(folder/'episodes.csv'))
    assert set(cards)==set(ep) and set(ep)<=set(plan)
    assert len(ep)==stat['observed']
    assert stat['complete']==(len(ep)==len(plan))
    if not partial:assert stat['complete']
    assert section['config']==cfg['tasks']
    calls=defaultdict(Counter)
    for c in csvrows(folder/'calls.csv'):
        k=c['id'];s=calls[k]
        assert k in ep and int(c['turn'])==s['turns']+1 and int(c['sim_before'])==s['n'],k
        assert 0<=int(c['cached_input_tokens'])<=int(c['input_tokens'])
        for field in ('input_tokens','output_tokens','cached_input_tokens'):
            s[field]+=int(c[field])
        s.update(dict(n=int(c['executed']),turns=1,images=int(c['input_images'])))
    actions=Counter()
    for row in csvrows(folder/'native_actions.csv'):
        k=row['id'];actions[k]+=1
        assert k in ep and actions[k]==int(row['row'])
        m3l=ep[k]['task']=='M3L'
        assert int(row['sim_ms'])==actions[k]*(22 if m3l else 50)
        values=[row['u'+str(i)] for i in range(1,8)]
        dim=3 if m3l else 7
        assert all(isfinite(float(x)) for x in values[:dim]) and not any(values[dim:])
    assert set(calls)==set(ep)
    matched=defaultdict(dict);total=Counter();arm=defaultdict(Counter)
    for k,e in ep.items():
        p=plan[k];card=cards[k];t=e['task'];a=e['arm']
        assert e['phase']==name
        for key in ('scene','arm','task','rep','slot'):assert str(p[key])==e[key]==str(card[key])
        assert json.loads(e['init'])==p['init']
        for key in ('turns','n','images','input_tokens','output_tokens','cached_input_tokens'):
            assert int(e[key])==calls[k][key]==card[key],(k,key)
        assert int(e['uncached_input_tokens'])==int(e['input_tokens'])-int(e['cached_input_tokens'])
        n=actions[k];ok=int(e['success']);caps=cfg['tasks'][t]['caps']
        assert n==int(e['n'])<=caps[-1] and ok==card['success'] in (0,1)
        scores=[int(ok and n<=nmax) for nmax in caps]
        assert scores==sorted(scores)==card['wins'] and caps==card['caps']
        if main:
            assert scores==[int(e['success_'+x]) for x in MULT]
            assert caps==[int(e['limit_'+x]) for x in MULT]
        else:assert [int(e['max_rows'])]*4==caps
        assert sha(SITE/'films'/(k+'.mp4'))==e['mp4_sha']
        trace=obj(SITE/'traces'/(k+'.json'))
        assert trace['id']==k and len(trace['steps'])==int(e['turns'])
        assert len(trace['pad_N'])==n+1 and sum(x['length'] for x in trace['steps'])==n
        assert a not in matched[e['scene']]
        matched[e['scene']][a]=(e['init_sha'],scores)
        stats=Counter(dict(zip(MULT,scores)))
        stats['count']=1
        stats+=calls[k]
        total+=stats;arm[a]+=stats
    for a,s in list(arm.items())+[('*',total)]:
        z=stat['all'] if a=='*' else stat['by_arm'][a]
        assert s['count']==z['n'] and [s[x] for x in MULT]==z['wins']
        assert s['turns']==z['calls'] and s['input_tokens']==z['input'] and s['cached_input_tokens']==z['cached']
        assert round(100*s['cached_input_tokens']/s['input_tokens'],4)==z['cache_rate']
    assert total['n']==stat['total_steps']
    assert all(len({u[0] for u in group.values()})==1 for group in matched.values())
    assert sum(len(v)==4 for v in matched.values())==stat['matched']
    if not partial:
        assert len(matched)==(180 if main else 54)==stat['matched']
        index=unique(csvrows(folder/'archives.csv'),'filename')
        assert sorted(x for r in index.values() for x in r['ids'].split())==sorted(ep)
        for file,r in index.items():
            assert r['phase']==name and file.startswith(name+'-'+r['task']+'-')
            assert all(ep[k]['task']==r['task'] for k in r['ids'].split())
            assert int(r['episodes'])==len(r['ids'].split()) and len(r['sha256'])==64
            if assetdir:
                asset=assetdir/file
                assert asset.stat().st_size==int(r['bytes']) and sha(asset)==r['sha256']
        media=unique(csvrows(folder/'media.csv'))
        assert media.keys()==ep.keys() and all(r['sha256']==ep[k]['mp4_sha'] for k,r in media.items())
        gal=obj(SITE/'signals/gallery.json')['datasets'][name]
        assert len(gal)==18 and all(v['id'] in ep and v['id'].endswith('01-A') for v in gal.values())
        if main:
            pairs=list(csvrows(folder/'paired.csv'))
            assert len(pairs)==24 and len({(p['multiplier'],p['left'],p['right']) for p in pairs})==24
            for item in pairs:
                i=MULT.index(item['multiplier']);l=item['left'];r=item['right']
                events=Counter((g[l][1][i],g[r][1][i]) for g in matched.values())
                for key,outcome in zip(('left_only','right_only','both','neither'),((1,0),(0,1),(1,1),(0,0))):
                    assert int(item[key])==events[outcome]
                assert float(item['difference_pp'])==round((events[1,0]-events[0,1])*100/180,4)
                assert bool(item['p_holm'])==(i==2)
    print(name,len(ep),'episodes',stat['matched'],'matched groups',total['turns'],'calls',total['n'],'commands','wins',[total[x] for x in MULT] if main else total['1.5'])
    return ep

def check_resume(episodes,assetdir=None):
    """Validate the completed subset at the application update boundary."""
    import zipfile
    proof=obj(ROOT/'data/resume.json')
    change=proof['checkpoint_utc']
    sealed={k for k,e in episodes.items() if e['finished']<=change}
    assert len(sealed)==proof['completed']
    assert sum(int(episodes[k]['turns']) for k in sealed)==proof['responses']
    assert proof['cli']==obj(ROOT/'data/implementation.json')['cli']
    assert max(episodes[k]['finished'] for k in sealed)==proof['last_completed_utc']<change<proof['resumed_utc']
    waiting={k for k,e in episodes.items() if k not in sealed and e['started']<=change}
    assert sorted(waiting)==proof['waiting_without_responses']
    for c in csvrows(SITE/'tables/main/calls.csv'):
        if c['id'] in sealed:assert c['finished']<=change
        else:assert c['started']>=proof['resumed_utc']
    if assetdir:
        hashes={}
        for row in csvrows(SITE/'tables/main/archives.csv'):
            with zipfile.ZipFile(assetdir/row['filename']) as archive:
                for k in row['ids'].split():
                    if k in sealed:
                        hashes[k]=hashlib.sha256(archive.read('runs/'+k+'/summary.json')).hexdigest()
        body=''.join(k+' '+hashes[k]+'\n' for k in sorted(sealed))
        assert hashlib.sha256(body.encode()).hexdigest()==proof['summaries_sha256']
    print('verified CLI update boundary',len(sealed),'completed episodes',len(waiting),'waiting')

def check(partial=False,assetdir=None):
    assert __debug__,'Run without -O to enable checks'
    record=obj(SITE/'study.json')
    assert tuple(record['multipliers'])==MULT and len(record['tasks'])==18
    base=obj(ROOT/'data/protocol.json')
    datasets=record['datasets'];assert 'calibration' in datasets
    pilot=check_phase('calibration',datasets['calibration'],partial,assetdir)
    if not partial:
        main=obj(ROOT/'data/main.json')
        timing=obj(ROOT/'data/freeze.json')
        assert len(pilot)==timing['calibration_episodes']
        assert sha(ROOT/'data/main.json')==timing['main_sha256']
        assert max(x['finished'] for x in pilot.values())==timing['calibration_last_finished_utc']
        assert timing['calibration_last_finished_utc']<=timing['limits_sealed_utc']<timing['main_first_request_utc']
        assert base['plan']==main['plan']
        check_limits(pilot,base,main)
    if 'main' in datasets:
        observed=check_phase('main',datasets['main'],partial,assetdir)
        assert not set(pilot).intersection(observed)
        if not partial:
            assert max(x['finished'] for x in pilot.values())<min(x['started'] for x in observed.values())
            assert min(c['started'] for c in csvrows(SITE/'tables/main/calls.csv'))==timing['main_first_request_utc']
            check_resume(observed,assetdir)
    if not partial:
        expected=set().union(*(set(x['id'] for x in d['runs']) for d in datasets.values()))
        assert expected=={f.stem for f in (SITE/'films').glob('*.mp4')}=={f.stem for f in (SITE/'traces').glob('*.json')}
    print('public data checks passed')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--partial',action='store_true')
    p.add_argument('--archives',type=Path)
    args=p.parse_args()
    check(args.partial,args.archives)
