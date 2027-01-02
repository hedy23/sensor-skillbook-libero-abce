"""Recompute per-trial scores and receipt metrics independently of the live counters."""
from pathlib import Path
import hashlib,io,sys,json,zipfile,collections,datetime,math,os
import numpy as np
from protocol import *
from stages import DATA,plans,load_stage
from session_policy import incremental
from model_profile import MODEL,EFFORT
from drive import fingerprint,prior

CODE=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x).hexdigest()
def utc(t):return datetime.datetime.fromisoformat(t)
def counted(rows):
    c=collections.Counter()
    for x in rows:c.update(x)
    return c
def archived_turns(folder):
    return [read(p) for p in sorted((folder/'turns').glob('*.json'))]

def check_turns(folder,rec,case,cfg,requests):
    turns=archived_turns(folder)
    assert len(turns)==rec['turns']
    index=collections.defaultdict(list)
    for r in requests:index[r['turn']].append(r)
    assert list(index)[0]==0 and set(index)<=set(range(len(turns)+1))
    prev=0;calls=[];streak=0;invalid=0;seen=set();prior_id=0
    policy=(CODE/'policy.txt').read_text(encoding='utf-8')+'\nAttachment numbering restarts at 1 with each observation. Respond only with the next action.\n'
    m3=case['task']=='M3L';arm=case['arm']
    new_images=set();last_count=0
    for j,turn in enumerate(turns):
        assert turn['index']==j
        frame=turn['frame'];reply=turn['reply'];current=frame['view'];m=frame['context']
        assert m['instruction']==requests[0]['response']['instruction']
        assert m['mode']==arm and m['max_rows']==cfg['caps'][-1]
        assert set(m)<={'instruction','profile','mode','fixed','max_rows','dt_ms','thermal_informative','surface_z_mm'}
        assert set(current)<={'rows_used','rows_left','proprio','sensors','terminated','invalid','already_read','grip_command'}
        assert frame['init_sha']==rec['init_sha'] and frame['turn']==j
        assert current['rows_used']==prev and current['rows_left']==cfg['caps'][-1]-prev
        if index[j]:
            recent=index[j][-1]['response']
            assert set(recent['sensors'])==set(current['sensors'])
        else:assert current.get('invalid') and not current['sensors']
        if arm in 'CE':
            seen.update(current['sensors'])
            assert sorted(seen)==current['already_read']
        images=[folder/'inputs'/p for p in frame['images']]
        new_images.update(p.name for p in images)
        assert fingerprint(frame,images)==turn['fingerprint']
        assert reply['requested']==dict(model=MODEL,effort=EFFORT)
        assert set(reply['event_types'])<=set(('userMessage','agentMessage','reasoning'))
        body=json.loads(turn['prompt']);assert body['latest_observation']==current
        if reply['block_turn']==1:
            assert body['episode']==m
            if j:
                assert body['recovered_history']==[prior(u) for u in turns[max(0,j-10):j]]
            else:assert 'recovered_history' not in body
            wire=policy+turn['prompt']
        else:
            assert 'recovered_history' not in body
            assert reply['block_turn']==last_count+1
            wire,images=incremental(turn['prompt'],images)
        last_count=reply['block_turn']
        assert reply['wire_sha256']==sha(wire.encode()) and reply['wire_images']==[digest(p) for p in images]
        assert sorted(v['attachment'] for v in current['sensors'].values() if 'attachment' in v)==list(range(1,len(images)+1))
        a=reply.get('action',{});u=reply['usage']
        assert 0<=u['cached_input_tokens']<=u['input_tokens']
        assert 0<=u['reasoning_output_tokens']<=u['output_tokens'] and reply['wall_s']>=0
        group=index[j+1]
        err=(not group) or (j+1==len(turns) and rec['stop']=='five_consecutive_invalid')
        if not group:
            assert j+1<len(turns) and turns[j+1]['frame']['view'].get('invalid')
        elif not err:
            assert not set(a.get('sensors',[]))-set(CHANNELS)
            if a['op']=='observe':assert len(a['sensors'])==1 and a['sensors'][0] not in seen
            if a['op']=='move':
                assert 1<=a['steps']<=60 and (arm=='E' or not a['sensors']) and not current.get('terminated')
        if err:
            invalid+=1;streak+=1
            assert not group if streak<5 else (len(group)==1 and group[0]['request']['op']=='give_up')
        else:
            streak=0
            op=a['op']
            if op=='move':
                assert 0<len(group)<=min(a['steps'],current['rows_left'])
                assert len(group)==min(a['steps'],current['rows_left']) or group[-1]['response']['terminated']
                for i,row in enumerate(group):
                    req=row['request']
                    assert req['op']=='move' and req.get('observe_after',[])==(a['sensors'] if i==min(a['steps'],current['rows_left'])-1 else [])
                seen.clear()
            elif op=='observe':
                assert len(group)==1 and group[0]['request']==dict(op=op,name=a['sensors'][0])
            else:assert len(group)==1 and group[0]['request']['op']==op
        n=sum(z['request']['op']=='move' for z in group)
        calls.append(dict(id=case['id'],turn=j+1,block_turn=reply['block_turn'],started=turn['started'],finished=reply['finished_utc'],
          op=a.get('op','invalid'),error=bool(err),sim_before=prev,executed=n,
          selected='|'.join(a.get('sensors') or []),displayed='|'.join(current['sensors']),
          input_images=len(images),input_sha=reply['wire_sha256'],wall_s=round(reply['wall_s'],5),**u))
        prev+=n
    assert prev==rec['n'] and invalid==rec['invalid']
    assert new_images=={p.name for p in (folder/'inputs').glob('*.png')}
    return calls

def check_raw(folder,rec,case,cfg,full):
    assert digest(folder/'raw.zip')==rec['raw_sha']
    assert digest(folder/'replay.mp4')==rec['mp4_sha']
    with (folder/'replay.mp4').open('rb') as f:assert f.read(8)[4:]==b'ftyp'
    n=0;count=collections.Counter();seen=set();sensor_bytes=0;commands=[]
    a=case['arm'];t=case['task'];m3=t=='M3L';width=11 if m3 else 25
    with zipfile.ZipFile(folder/'raw.zip') as z:
        rows=list(map(json.loads,z.read('requests.jsonl').splitlines()))
        assert rows[0]['request']=={'op':'begin'} and rows[-1]['request']['op'] in ('finish','give_up')
        expected={'requests.jsonl','physics.npz','contact-raw.npz'}
        if not m3:expected.update(['terminal.json','contact-solver.npz'])
        with np.load(io.BytesIO(z.read('physics.npz'))) as f:
            states=f['qpos_qvel_ctrl']
            assert states.shape==(rec['n']+1,sum(f['widths'])) and np.isfinite(states).all()
            assert sha(states[0].tobytes())==rec['init_sha']
        with np.load(io.BytesIO(z.read('contact-raw.npz'))) as f:
            total=rec['n']*width+1
            assert f['width']==width and np.array_equal(f['tick'],np.arange(total)) and np.allclose(f['time_s'],f['tick']/500)
            forces=f['force_N']
            assert forces.shape==(total,2,77,3) and np.isfinite(forces).all()
        for idx,row in enumerate(rows):
            req=row['request'];pub=row['response'];op=req['op']
            assert pub['command']==op and idx==pub['id']
            assert ('success' in pub)==(idx==len(rows)-1)
            if op=='move':
                n+=1;seen=set();mat=np.asarray(req['actions']);commands.extend(mat.tolist())
                assert mat.shape==(1,3 if m3 else 7) and np.isfinite(mat).all() and abs(mat).max()<=1
            assert row['n']==n and abs(pub['simulation_s']-n*cfg['dt'])<1e-5
            if op in ('begin','move'):
                names=CHANNELS if a=='A' else cfg['fixed'] if a=='B' else req.get('observe_after',[])
            elif op=='observe':
                assert a in 'CE' and req['name'] in CHANNELS
                names=[req['name']]
            else:names=[]
            assert set(pub['sensors'])==set(names) and not seen.intersection(names)
            seen.update(names);count.update(names)
            raw=sum(math.prod(x['shape'])*np.dtype(x['dtype']).itemsize for x in pub['sensors'].values())
            assert raw==pub['raw_bytes']
            sensor_bytes+=raw
            assert all(v['age_s']>=0 and v['t_s']<=pub['simulation_s']+1e-6 for v in pub['sensors'].values())
            if names:
                name=f'observation_{idx:04}.npz'
                assert pub['file']==name
                expected.add(name)
                if full:
                    with np.load(io.BytesIO(z.read(name))) as packet:
                        assert set(packet.files)==set(names)
                        for k in packet.files:
                            value=packet[k];meta=pub['sensors'][k]
                            assert list(value.shape)==meta['shape'] and str(value.dtype)==meta['dtype'] and np.isfinite(value).all()
                            if k=='feel_contact':
                                assert np.array_equal(value,forces[(n-1)*width+1 if n else 0:n*width+1])
        assert set(z.namelist())==expected and len(z.namelist())==len(expected)
        assert len(rows)==rec['rows'] and n==rec['n'] and n<=cfg['caps'][-1] and rec['caps']==cfg['caps']
        assert sensor_bytes==rec['raw_bytes'] and count==collections.Counter(rec['signals'])
        assert int(rows[-1]['response']['success'])==rec['success'] in (0,1)
        if rows[-1]['request']['op']=='give_up':assert rec['success']==0
        if not m3:
            terminal=json.loads(z.read('terminal.json'))
            assert terminal['success']==rec['success'] and terminal['steps']==n
            assert sha(np.array(commands,dtype='float64').tobytes())==terminal['action_sha']
            if full:z.read('contact-solver.npz')
        else:
            if rec['success']:assert rows[-1]['response']['terminated']
        assert rec['wins']==[int(rec['success']==1 and n<=c) for c in cfg['caps']]
        return rows

def verify(folder,case,cfg,full=True):
    rec=read(folder/'summary.json')
    for k in ('id','task','scene','arm','rep'):assert rec[k]==case[k]
    assert read(folder/'started.json')['case']==case
    rows=check_raw(folder,rec,case,cfg,full)
    calls=check_turns(folder,rec,case,cfg,rows)
    return rec,calls

def validate(phase,strict=False,full=True,root=WORK/'runs'):
    cfg=read(DATA/(phase+'.json'))
    selected=[];states={};calls=[]
    for case in cfg['plan']:
        folder=root/case['id']
        if not (folder/'summary.json').exists() and not strict:continue
        print('checking',case['id'],end='\r',flush=True)
        r,c=verify(folder,case,cfg['tasks'][case['task']],full)
        assert states.setdefault(case['scene'],r['init_sha'])==r['init_sha']
        assert r['phase']==phase
        selected.append(r);calls.extend(c)
    print(phase,'records',len(selected),'scenes',len(states),'turns',len(calls),'sensor_bytes',sum(s['raw_bytes'] for s in selected))
    if strict:assert len(selected)==len(cfg['plan'])
    return selected,calls
if __name__=='__main__':
    name='main' if '--main' in sys.argv else 'calibration'
    validate(name,'--strict' in sys.argv,'--quick' not in sys.argv)
