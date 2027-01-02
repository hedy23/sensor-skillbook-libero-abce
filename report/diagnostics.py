"""Descriptive checks made after viewing the first lab calibration examples.

No model or simulator calls. All calculations use only published files.
The annotations have no effect on recorded actions, budget or official scores.
"""
from check_public import SITE,ARMS,obj,csvrows,unique
from collections import Counter,defaultdict
import csv,json

def write(path,rows):
    if rows:
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

FIELDS='actual_doses invalid_presses first_ready_s plunger_mm peak_N peak_200ms_N sustained_ok docked locked lost exact endpoint_ok'.split()
def lab_row(episode,trace):
    z=trace['judge'];last=trace['steps'][-1]
    answer=last.get('estimate') if last['op']=='finish' and not last['error'] else None
    x=dict(id=episode['id'],arm=episode['arm'],rep=episode['rep'],success=episode['success'],
           expected=json.loads(episode['init'])['endpoint'],estimate=answer,
           **{k:z.get(k) for k in FIELDS})
    assert z['success']==int(x['success'])
    if x['actual_doses'] is not None:
        assert x['exact']==int(answer==x['expected'])
        assert x['endpoint_ok']==int(x['actual_doses']==x['expected']+1 and x['exact'])
        if int(x['success']):
            assert x['sustained_ok'] and x['locked'] and x['docked'] and x['endpoint_ok'] and not x['invalid_presses']
    return x

def result(e,limit):
    if int(e['success']):
        return 'within_limit' if int(e['n'])<=limit else 'later_success'
    if e['stop']!='finish':return e['stop']
    return 'finish_failed_at_cap' if int(e['n'])==int(e.get('max_rows') or e['limit_1.5']) else 'finish_failed_before_cap'

def response_counts(root,trials):
    # The old SO-101 can experiment counted all responses toward a 48-call cap.
    # These are descriptive counts from the new study, not a policy intervention.
    by_id=defaultdict(list)
    for c in csvrows(root/'calls.csv'):by_id[c['id']].append(c)
    assert set(by_id)==set(trials)
    rows=[]
    for k,e in trials.items():
        calls=by_id[k]
        assert len(calls)==int(e['turns']) and [int(c['turn']) for c in calls]==list(range(1,len(calls)+1))
        item=dict(id=k,arm=e['arm'],task=e['task'],rep=e['rep'],responses=len(calls),over_48=int(len(calls)>48),
                  end_op=e['stop'],steps=int(e['n']),success_1_25=int(e['success_1.25']),success_1_5=int(e['success_1.5']))
        for stem,section in [('first',calls[:48]),('later',calls[48:])]:
            counts=Counter('invalid' if x['error']=='True' else x['op'] for x in section)
            for op in ('move','observe','finish','give_up','invalid'):item[stem+'_'+op]=counts[op]
            assert sum(item[stem+'_'+op] for op in ('move','observe','finish','give_up','invalid'))==len(section)
            item[stem+'_steps']=sum(int(x['executed']) for x in section)
        assert item['first_steps']+item['later_steps']==item['steps']
        assert item['first_observe']+item['later_observe']==int(e['observe'])
        assert item['first_move']+item['later_move']==int(e['moves'])
        rows.append(item)
    write(root/'response48.csv',rows)
    out=[]
    for subset in ('all','O1'):
        for a in ARMS:
            group=[r for r in rows if r['arm']==a and (subset=='all' or r['task']==subset)]
            after=[r for r in group if r['over_48']]
            out.append(dict(subset=subset,arm=a,n=len(group),over_48=len(after),
                within_limit=sum(r['success_1_25'] for r in group),
                within_limit_by_48=sum(r['success_1_25'] for r in group if not r['over_48']),
                within_limit_after_48=sum(r['success_1_25'] for r in after),
                final_success=sum(r['success_1_5'] for r in group),
                final_success_after_48=sum(r['success_1_5'] for r in after),
                first_48_observe_in_long_trials=sum(r['first_observe'] for r in after),
                first_48_move_in_long_trials=sum(r['first_move'] for r in after)))
    write(root/'response48_by_arm.csv',out)
    return rows

def recoveries(root,trials):
    """Keep all trials in the primary result and omit complete scenes only here."""
    rows=[]
    counts=Counter()
    for c in csvrows(root/'calls.csv'):
        turn=int(c['turn'])
        if turn==1 or int(c['block_turn'])!=1:continue
        k=c['id'];e=trials[k];counts[k]+=1
        n=int(c['sim_before']);cap=int(e['limit_1.25'])
        rows.append(dict(id=k,scene=e['scene'],arm=e['arm'],turn=turn,started=c['started'],
                        prior_decisions=min(10,turn-1),sim_before=n,primary_limit=cap,past_primary=int(n>cap),
                        primary_success=int(e['success_1.25']),final_success=int(e['success_1.5'])))
    assert all(int(t['context_restarts'])==counts[k] for k,t in trials.items())
    write(root/'reconnections.csv',rows)
    drop={r['scene'] for r in rows}
    kept=[e for e in trials.values() if e['scene'] not in drop]
    assert all(n==4 for n in Counter(e['scene'] for e in kept).values())
    result=[]
    for a in ARMS:
        group=[e for e in kept if e['arm']==a]
        row=dict(arm=a,removed_scenes=len(drop),n=len(group))
        for k in ('0.8','1.0','1.25','1.5'):
            wins=sum(int(e['success_'+k]) for e in group)
            row['success_'+k]=wins
            row['percent_'+k]=round(100*wins/len(group),4) if group else None
        result.append(row)
    write(root/'uninterrupted_scenes.csv',result)
    return rows,result

def scene_counts(trials):
    """At each cap count scenes where none, some, or all four succeed."""
    scenes=defaultdict(dict)
    for e in trials.values():
        g=scenes[e['scene']]
        assert e['arm'] in ARMS and e['arm'] not in g
        g[e['arm']]=e
    assert scenes and all(len(g)==4 for g in scenes.values())
    rows=[]
    for k in ('0.8','1.0','1.25','1.5'):
        freq=Counter()
        for g in scenes.values():
            outcomes=[int(e['success_'+k]) for e in g.values()]
            assert all(y in (0,1) for y in outcomes)
            freq[sum(outcomes)]+=1
        rows.append(dict(multiplier=k,scenes=len(scenes),none=freq[0],one=freq[1],two=freq[2],
                         three=freq[3],all_four=freq[4],mixed=freq[1]+freq[2]+freq[3]))
    return rows

def process(phase,section,channels):
    root=SITE/'tables'/phase
    trials=unique(csvrows(root/'episodes.csv'))
    seen=Counter();available=Counter();shown=Counter();used=Counter()
    outcome=[];labs=[]
    for e in trials.values():
        k=e['id'];z=e['arm']
        trace=obj(SITE/'traces'/(k+'.json'))
        assert trace['id']==k
        if e['task']=='lab':labs.append(lab_row(e,trace))
        last=trace['steps'][-1]
        mode='max_rows' if phase=='calibration' else 'limit_1.25'
        tag=result(e,int(e[mode]))
        assert tag in ('within_limit','later_success','finish_failed_at_cap','finish_failed_before_cap','give_up','five_consecutive_invalid'),(k,tag)
        if phase=='main':assert int(e['success_1.25'])==int(tag=='within_limit')
        else:assert int(e['success'])==int(tag=='within_limit')
        at_cap=int(e['n'])==int(e.get('max_rows') or e['limit_1.5'])
        sensors=Counter(s for t in trace['steps'] for s in t['sensors'])
        assert set(sensors)<=set(channels)
        deliveries=sum(int(e[s]) for s in channels)
        for s in channels:
            assert 0<=sensors[s]<=int(e[s])
            seen[z,s]+=sensors[s]
            available[z,s]+=int(e[s])
            shown[z,s]+=sensors[s]>0
            used[z,s]+=int(e[s])>0
        outcome.append(dict(id=k,arm=z,task=e['task'],rep=e['rep'],outcome=tag,limit=int(e[mode]),steps=e['n'],at_cap=int(at_cap),
            stop=e['stop'],official_success=e['success'],last_op=last['op'],invalid=e['invalid'],calls=e['turns'],moves=e['moves'],
            observe=e['observe'],sensor_packets=deliveries,shown_packets=sum(sensors.values()),shown_kinds=len(sensors),
            turns_with_sensors=sum(bool(x['sensors']) for x in trace['steps'])))
    write(root/'outcomes.csv',outcome)
    write(root/'lab.csv',labs)
    n=Counter(e['arm'] for e in trials.values())
    totals=[dict(arm=a,channel=s,n=n[a],trials_returned=used[a,s],trials_shown=shown[a,s],packets=available[a,s],
             shown=seen[a,s]) for a in ARMS for s in channels]
    write(root/'sensor_use.csv',totals)
    if phase=='main':response_counts(root,trials)
    if section['summary']['complete']:
        if phase=='main':
            recoveries(root,trials)
            write(root/'scene_counts.csv',scene_counts(trials))
        assert len(labs)==(12 if phase=='calibration' else 40)
    print(phase,len(outcome),'episodes',len(labs),'lab records',dict(Counter(x['outcome'] for x in outcome)))

def build():
    data=obj(SITE/'study.json')
    for phase,ds in data['datasets'].items():
        process(phase,ds,data['channels'])
if __name__=='__main__':build()
