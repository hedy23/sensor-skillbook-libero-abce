"""Rebuild the offline-friendly public tables and per-episode viewer data."""
from pathlib import Path
from datetime import datetime,timezone
import sys,json,shutil,zipfile,collections,csv,os,itertools,hashlib
import numpy as np
from protocol import *
from stages import DATA
from verify import verify,archived_turns,utc
from analysis import describe,paired_sets,pairs,sensitivities,calibrate,cache_strata,rate,mean,med,by
DOC=ROOT/'docs'
def csvfile(path,rows):
    if not rows:return
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        for r in rows:
            assert set(r)==set(rows[0])
            out.writerow({k:compact(v) if type(v) in (dict,list) else v for k,v in r.items()})
def totals(rec,trial_calls,case):
    x={k:sum((a.get(k) or 0) for a in trial_calls) for k in ('input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens','cache_write_input_tokens')}
    x['uncached_input_tokens']=x['input_tokens']-x['cached_input_tokens']
    x['observe']=sum(a['op']=='observe' and not a['error'] for a in trial_calls)
    x['moves']=sum(a['op']=='move' and not a['error'] for a in trial_calls)
    x['images']=sum(a['input_images'] for a in trial_calls)
    x['context_restarts']=sum(a['block_turn']==1 for a in trial_calls)-1
    x['model_s']=round(sum(a['wall_s'] for a in trial_calls),3)
    x['elapsed_s']=round((utc(rec['finished'])-utc(rec['started'])).total_seconds(),3)
    x['hit_pct']=rate(x['cached_input_tokens'],x['input_tokens'])
    return {**rec,**x,'slot':case['slot'],'init':case['init']}

def public_row(rec):
    out={k:v for k,v in rec.items() if k not in ('signals','wins','caps')}
    out.update(rec['signals'])
    if rec['phase']=='calibration':out['max_rows']=rec['caps'][-1]
    else:
        for j,k in enumerate(MULT):
            out['limit_'+k]=rec['caps'][j]
            out['success_'+k]=rec['wins'][j]
    return out

def trace(folder,r,calls):
    turns=archived_turns(folder)
    steps=[]
    for q,c in zip(turns,calls):
        v=q['frame']['view'];a=q['reply'].get('action',{})
        p=v['proprio'];one=dict(i=c['turn'],n=c['sim_before'],length=c['executed'],op=c['op'],xyz=p['xyz_mm'],
                gap=p.get('gap_mm',p.get('finger_distance_mm')),sensors=c['displayed'].split('|') if c['displayed'] else [],
                request=c['selected'].split('|') if c['selected'] else [],wall=c['wall_s'],input=c['input_tokens'],hit=c['cached_input_tokens'],
                output=c['output_tokens'],error=c['error'])
        if a.get('xyz_mm') is not None:one.update(target=a['xyz_mm'],grip=a.get('grip'),yaw=a.get('yaw_deg'),pitch=a.get('pitch_deg'))
        if a.get('estimate') is not None:one.update(estimate=a['estimate'])
        for k,d in v['sensors'].items():
            if k=='feel_contact':one['peak']=d['peak_LR_norm_N']
            if k=='sense_heat':one['degrees']=[u[2] for u in d['min_max_uvC']]
            if k=='measure_depth':one['depth']=d['depth_mm_p5_50_95']
            if k=='listen':one['rms']=d['rms']
        steps.append(one)
    with zipfile.ZipFile(folder/'raw.zip') as z:
        # This force trace is read only by human observers, never by the policy.
        import io
        with np.load(io.BytesIO(z.read('contact-raw.npz'))) as f:
            pad=np.linalg.norm(f['force_N'].astype('float64').sum(2),axis=-1)
            w=int(f['width'])
            values=np.vstack([pad[0],pad[1:].reshape(-1,w,2).max(1)]).round(3).tolist()
        judge=json.loads(z.read('terminal.json')) if 'terminal.json' in z.namelist() else {'success':r['success']}
        judge={k:v for k,v in judge.items() if k not in ('action_sha','end_sha')}
        native=[]
        for row in map(json.loads,z.read('requests.jsonl').splitlines()):
            if row['request']['op']=='move':native.append(row['request']['actions'][0])
    assert len(values)==r['n']+1 and len(native)==r['n']
    return dict(id=r['id'],instruction=turns[0]['frame']['context']['instruction'],steps=steps,pad_N=values,judge=judge),native

def package_one(case,cfg,full=True,restore=False):
    ep=case['id'];folder=WORK/'runs'/ep
    audit=WORK/'verified'/(ep+'.json');tr=DOC/'traces'/(ep+'.json');video=DOC/'films'/(ep+'.mp4')
    if restore and audit.exists() and tr.exists() and video.exists():
        cached=read(audit)
        if (cached['summary']==digest(folder/'summary.json') and cached['video']==digest(video) and cached['trace']==digest(tr)
           and cached['deep'] and cached['validator']==digest(CODE/'verify.py') and cached['exporter']==digest(__file__)):
            return cached['row'],cached['calls'],cached['native']
    rec,calls=verify(folder,case,cfg,full)
    row=totals(rec,calls,case)
    frames,native=trace(folder,row,calls)
    save(tr,frames);video.parent.mkdir(exist_ok=True,parents=True)
    if not video.exists() or digest(video)!=row['mp4_sha']:shutil.copyfile(folder/'replay.mp4',video)
    assert digest(video)==row['mp4_sha']
    assert len(native)==row['n'] and sum(q['executed'] for q in calls)==row['n']
    save(audit,dict(summary=digest(folder/'summary.json'),video=digest(video),trace=digest(tr),row=row,calls=calls,native=native,
                 deep=full,validator=digest(CODE/'verify.py'),exporter=digest(__file__)))
    return row,calls,native

CODE=Path(__file__).resolve().parent
def public_data(rec):
    fields=('id','task','scene','arm','rep','slot','n','success','wins','caps','turns','invalid','observe','moves','model_s','stop',
            'raw_bytes','input_tokens','cached_input_tokens','output_tokens','images','stride','hit_pct','signals','context_restarts')
    return {k:rec[k] for k in fields}

def assemble(phase,partial=False,restore=False):
    cfg=read(DATA/(phase+'.json'));rows=[];calls=[];actions=[];states={}
    print('building',phase,flush=True)
    for case in cfg['plan']:
        ep=case['id']
        if not (WORK/'runs'/ep/'summary.json').exists() and partial:continue
        r,c,native=package_one(case,cfg['tasks'][case['task']],True,restore)
        assert r['phase']==phase and states.setdefault(case['scene'],r['init_sha'])==r['init_sha']
        rows.append(r);calls+=c
        for j,d in enumerate(native,1):
            actions.append(dict(id=ep,row=j,sim_ms=round(cfg['tasks'][case['task']]['dt']*1000*j),
                **{'u'+str(i+1):d[i] if i<len(d) else None for i in range(7)}))
        if len(rows)%20==0:print(phase,len(rows),len(calls),len(actions),flush=True)
    if not rows:return None
    complete=len(rows)==len(cfg['plan'])
    assert complete or partial
    root=DOC/'tables'/phase
    csvfile(root/'episodes.csv',[public_row(r) for r in rows])
    csvfile(root/'calls.csv',calls)
    csvfile(root/'native_actions.csv',actions)
    cache=cache_strata(calls)
    csvfile(root/'cache.csv',cache)
    byarm={a:describe([r for r in rows if r['arm']==a]) for a in ARMS}
    task_data={k:{a:describe([r for r in rows if r['task']==k and r['arm']==a]) for a in ARMS} for k in TASKS}
    def tab(v):
        q={k:value for k,value in v.items() if k not in ('wins','rates')}
        if phase=='calibration':q.update(success=v['wins'][-1],percent=v['rates'][-1])
        else:
            for j,m in enumerate(MULT):q['success_'+m]=v['wins'][j];q['percent_'+m]=v['rates'][j]
        return q
    csvfile(root/'arm_summary.csv',[dict(arm=a,**tab(v)) for a,v in byarm.items()])
    csvfile(root/'task_summary.csv',[dict(task=k,arm=a,**tab(v)) for k in TASKS for a,v in task_data[k].items()])
    contrasts=[];sensitivity=[];calibrated=[]
    if complete and phase=='main':
        contrasts=pairs(rows)
        sensitivity=sensitivities(rows,cfg)
        csvfile(root/'paired.csv',contrasts);csvfile(root/'sensitivity.csv',sensitivity)
        parts=[]
        for g in paired_sets(rows):
            parts.append(dict(scene=g['A']['scene'],task=g['A']['task'],rep=g['A']['rep'],**{a:g[a]['wins'][2] for a in ARMS},
                success_count=sum(r['wins'][2] for r in g.values())))
        csvfile(root/'paired_scenes.csv',parts)
    if phase=='calibration' and complete:
        calibrated=calibrate(rows,cfg)
        csvfile(root/'budgets.csv',calibrated)
        if (DATA/'main.json').exists():
            main=read(DATA/'main.json')
            for a in calibrated:
                k=a['task'];m=main['tasks'][k]
                assert [a['limit_'+x] for x in MULT]==m['caps'] and a['median']==m['median']
    unique=paired_sets(rows)
    overview=dict(phase=phase,complete=complete,expected=len(cfg['plan']),observed=len(rows),scenes=len(states),matched=len(unique),
      all=describe(rows),by_arm=byarm,tasks=task_data,cache=cache,pairs=contrasts,sensitivity=sensitivity,budgets=calibrated,
      total_steps=sum(r['n'] for r in rows),total_bytes=sum(r['raw_bytes'] for r in rows),restarts=sum(r['context_restarts'] for r in rows),
      first=min(r['started'] for r in rows),end=max(r['finished'] for r in rows),invalid=sum(r['invalid'] for r in rows),
      first_request=min(c['started'] for c in calls),last_response=max(c['finished'] for c in calls))
    save(root/'audit.json',overview)
    return dict(summary=overview,runs=[public_data(r) for r in rows],config=cfg['tasks'])

def build(partial=False,restore=False,calibration_only=False):
    payload={'tasks':TASKS,'multipliers':MULT,'channels':CHANNELS,'datasets':{}}
    phases=['calibration'] if calibration_only else ['calibration','main']
    for phase in phases:
        if not (DATA/(phase+'.json')).exists():
            if partial:continue
            raise FileNotFoundError(phase)
        result=assemble(phase,partial,restore)
        if result:
            payload['datasets'][phase]=result
            s=result['summary'];print(phase,s['observed'],s['all']['wins'],s['all']['cache_rate'])
    assert partial or list(payload['datasets'])==phases
    save(DOC/'study.json',payload)
if __name__=='__main__':build('--partial' in sys.argv,'--reuse' in sys.argv,'--calibration-only' in sys.argv)
