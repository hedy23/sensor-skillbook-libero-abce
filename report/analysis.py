"""Summaries and paired comparisons. Standard library and NumPy only."""
from collections import defaultdict,Counter
import itertools,math
from statistics import median, fmean
import numpy as np
from protocol import ARMS,MULT,TASKS,CHANNELS,caps

PAIRS=list(itertools.combinations(ARMS,2))
def rate(x,n,d=4):return round(100*x/n,d) if n else None
def mean(x):
    x=list(x)
    return round(fmean(x),4) if x else None
def med(x):
    x=list(x)
    return round(median(x),4) if x else None
def by(rows,key):
    out=defaultdict(list)
    for r in rows:out[key(r)].append(r)
    return out
def describe(rows):
    def values(k):return [r[k] for r in rows]
    n=len(rows);w=[sum(r['wins'][j] for r in rows) for j in range(4)]
    inp=sum(values('input_tokens'));hit=sum(values('cached_input_tokens'));out=sum(values('output_tokens'))
    return dict(n=n,wins=w,rates=[rate(v,n) for v in w],timeouts=sum(r['n']==r['caps'][-1] and not r['success'] for r in rows),
        mean_steps=mean(values('n')),mean_success_steps=mean(r['n'] for r in rows if r['success']),mean_turns=mean(values('turns')),
        mean_raw_mb=mean(v/1e6 for v in values('raw_bytes')),mean_model_s=mean(values('model_s')),
        mean_input=mean(values('input_tokens')),mean_uncached=mean(values('uncached_input_tokens')),mean_output=mean(values('output_tokens')),
        mean_observe=mean(values('observe')),mean_images=mean(values('images')),input=inp,cached=hit,uncached=inp-hit,output=out,
        cache_rate=rate(hit,inp),calls=sum(values('turns')),model_s=round(sum(values('model_s')),2),
        sensor_counts={k:sum(r['signals'][k] for r in rows) for k in CHANNELS})

def cluster(r):
    # Protect repetitions sharing the same placement, including task text changes.
    t,v=r['task'],r['init']
    if t in ('T1','T2','T3','Heat'):return ('bowl',v['layout'])
    if t=='lab':return (t,v['seed'])
    return (t,r['scene'])

def exact_sign_p(diffs):
    """Two-sided paired sign inversion, enumerating the distribution by convolution."""
    targets=abs(sum(diffs));dist=Counter({0:1})
    for x in diffs:
        if not x:continue
        tmp=Counter()
        for val,count in dist.items():
            tmp[val-x]+=count;tmp[val+x]+=count
        dist=tmp
    return sum(n for k,n in dist.items() if abs(k)>=targets)/sum(dist.values())

def holm(pvals):
    m=len(pvals);last=0.;result=[0.]*m
    for rank,i in enumerate(sorted(range(m),key=lambda j:pvals[j])):
        last=max(last,min(1.,(m-rank)*pvals[i]));result[i]=last
    return result

def paired_sets(rows):
    scenes=by(rows,lambda r:r['scene'])
    out=[]
    for s,z in scenes.items():
        g={r['arm']:r for r in z}
        if set(g)!=set(ARMS):continue
        assert len(z)==4 and len({r['init_sha'] for r in z})==1
        assert all(r['caps']==z[0]['caps'] and r['init']==z[0]['init'] for r in z)
        out.append(g)
    return out

def bootstrap_draws(scenes,n=10000):
    """Resample layout blocks within each task family, keeping all arms together."""
    rng=np.random.default_rng(20270102)
    clusters=by(list(range(len(scenes))),lambda i:cluster(scenes[i]['A']))
    keys=list(clusters)
    weights=np.zeros((n,len(keys)),dtype='int16')
    for family in set(k[0] for k in keys):
        idx=[j for j,k in enumerate(keys) if k[0]==family]
        # RNG seed by family so results never depend on Python hash randomisation.
        seed=20270102+sum((j+1)*ord(c) for j,c in enumerate(family))
        rng=np.random.default_rng(seed)
        weights[:,idx]=rng.multinomial(len(idx),[1/len(idx)]*len(idx),size=n)
    counts=np.array([len(clusters[k]) for k in keys],dtype=np.float64)
    return keys,weights,weights@counts

def pairs(rows):
    scenes=paired_sets(rows);assert 4*len(scenes)==len(rows) and scenes
    keys,w,den=bootstrap_draws(scenes)
    all_pairs=[]
    for j,m in enumerate(MULT):
        vals=[]
        for a,b in PAIRS:
            deltas=defaultdict(int);wins=Counter()
            steps=[];tokens=[];model_time=[];raw=[]
            for g in scenes:
                x,y=g[a],g[b];p=x['wins'][j];q=y['wins'][j]
                wins[p,q]+=1
                deltas[cluster(x)]+=p-q
                if p and q:steps.append(x['n']-y['n'])
                tokens.append(x['input_tokens']-y['input_tokens'])
                model_time.append(x['model_s']-y['model_s'])
                raw.append((x['raw_bytes']-y['raw_bytes'])/1e6)
            diff=[deltas[k] for k in keys]
            estimate=rate(sum(diff),len(scenes))
            ci=np.percentile(((w@np.asarray(diff,dtype=float))/den)*100,[2.5,97.5])
            vals.append(dict(multiplier=m,left=a,right=b,n=len(scenes),clusters=len(keys),
                left_only=wins[1,0],right_only=wins[0,1],both=wins[1,1],neither=wins[0,0],difference_pp=estimate,
                ci_low=round(float(ci[0]),3),ci_high=round(float(ci[1]),3),
                p_sign=exact_sign_p(diff) if j==2 else None,p_holm=None,
                matched_success_steps_delta=mean(steps),all_input_delta=mean(tokens),all_model_s_delta=mean(model_time),all_raw_mb_delta=mean(raw)))
        if j==2:
            for r,v in zip(vals,holm([r['p_sign'] for r in vals])):r['p_holm']=v
        all_pairs.extend(vals)
    return all_pairs

def sensitivities(rows,cfg):
    subsets=dict(all=list(TASKS),
      calibration_only=[t for t,z in cfg['tasks'].items() if z['basis']=='calibration'],
      minimum_three=[t for t,z in cfg['tasks'].items() if not z['few_successes']],
      libero15=[t for t in TASKS if t not in ('Heat','lab','M3L')],
      additional3=['Heat','lab','M3L'])
    for task in TASKS:subsets['exclude_'+task]=[t for t in TASKS if t!=task]
    out=[]
    for k,keep in subsets.items():
        group=[r for r in rows if r['task'] in keep]
        for a in ARMS:
            arm=[r for r in group if r['arm']==a]
            wins=sum(r['wins'][2] for r in arm)
            out.append(dict(subset=k,tasks=len(keep),arm=a,n=len(arm),wins=wins,percent=rate(wins,len(arm))))
    return out

def calibrate(pilot,pcfg):
    assert len(pilot)==216
    out=[]
    for t,meta in pcfg['tasks'].items():
        rows=[r for r in pilot if r['task']==t]
        good=[r for r in rows if r['success']]
        observed=[r['n'] for r in good]
        r0=meta['median']
        m=median(observed) if observed else r0
        leave=[]
        for skip in (1,2,3):
            subset=[r['n'] for r in good if r['rep']!=skip]
            leave.append(median(subset) if subset else r0)
        record=dict(task=t,category=meta['category'],ko=meta['ko'],external_n=len(meta['lengths']),external_median=r0,
            limit=meta['pilot_max'],calibration_success=len(good),successful_scenes=len({r['scene'] for r in good}),
            source='calibration' if observed else 'external',few_successes=len(good)<3,median=m,leave_one_min=min(leave),leave_one_max=max(leave))
        for a in ARMS:
            arm=[r['n'] for r in good if r['arm']==a]
            record['n_'+a]=len(arm);record['median_'+a]=med(arm)
        for k,h in zip(MULT,caps(observed or meta['lengths'])):record['limit_'+k]=h
        out.append(record)
    return out

def cache_strata(calls):
    out=[]
    for a in ARMS:
        arm=[r for r in calls if r['id'].endswith('-'+a)]
        for kind in ['all','first','followup','zero_hit','some_hit']:
            def use(r):
                return {'all':True,'first':r['turn']==1,'followup':r['turn']>1,'zero_hit':r['cached_input_tokens']==0,'some_hit':r['cached_input_tokens']>0}[kind]
            z=[r for r in arm if use(r)]
            inp=sum(r['input_tokens'] for r in z);hit=sum(r['cached_input_tokens'] for r in z)
            out.append(dict(arm=a,bucket=kind,n_calls=len(z),input_tokens=inp,cached_input_tokens=hit,uncached_input_tokens=inp-hit,
                rate=rate(hit,inp),mean_s=mean(r['wall_s'] for r in z),median_s=med(r['wall_s'] for r in z),
                p90_s=round(float(np.percentile([r['wall_s'] for r in z],90)),3) if z else None,
                mean_output=mean(r['output_tokens'] for r in z)))
    return out
