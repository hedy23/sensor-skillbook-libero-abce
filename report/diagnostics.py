"""Descriptive checks made after viewing the first lab calibration examples.

No model or simulator calls. All calculations use only published files.
The annotations have no effect on recorded actions, budget or official scores.
"""
from check_public import SITE,ARMS,obj,csvrows,unique
from collections import Counter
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
    if section['summary']['complete']:
        assert len(labs)==(12 if phase=='calibration' else 40)
    print(phase,len(outcome),'episodes',len(labs),'lab records',dict(Counter(x['outcome'] for x in outcome)))

def build():
    data=obj(SITE/'study.json')
    for phase,ds in data['datasets'].items():
        process(phase,ds,data['channels'])
if __name__=='__main__':build()
