"""Transparent examples of the seven channels at a single model decision."""
from protocol import *
from verify import archived_turns
from pathlib import Path
import io,numpy as np,sys,zipfile,shutil,wave
from stages import DATA
def export_one(folder,dest):
    r=read(folder/'summary.json')
    assert r['arm']=='A' and r['rep']==1
    turns=archived_turns(folder)
    def usable(t):
        f=t['frame']['view']
        return set(f['sensors'])==set(CHANNELS)
    candidates=[t for t in turns if usable(t) and t['frame']['view']['rows_used']>0] or [turns[0]]
    sample=max(candidates,key=lambda t:max(t['frame']['view']['sensors']['feel_contact']['peak_LR_norm_N']))
    f=sample['frame'];v=f['view'];n=v['rows_used']
    dst=dest/r['id'];dst.mkdir(exist_ok=True,parents=True)
    for k,sensor in v['sensors'].items():
        if 'attachment' not in sensor:continue
        i=sensor['attachment']-1
        orig=folder/'inputs'/f['images'][i]
        assert digest(orig)==sample['reply']['wire_images'][i]
        shutil.copyfile(orig,dst/(k+'.png'))
    with zipfile.ZipFile(folder/'raw.zip') as z:
        packets=[json.loads(z0) for z0 in z.read('requests.jsonl').splitlines()]
        part=next(q for q in packets if q['n']==n and q['request']['op'] in ('begin','move'))
        meta=part['response']
        with np.load(io.BytesIO(z.read(meta['file']))) as p:
            snd=p['listen'];assert snd.ndim==1 and snd.dtype==np.dtype('<i2')
            assert meta['sensors']['listen']['rate_hz']==48000
            with wave.open(str(dst/'listen.wav'),'wb') as out:
                out.setnchannels(1);out.setframerate(48000);out.setsampwidth(2);out.writeframes(snd.tobytes())
            forces=p['feel_contact'].astype('float64')
            norm=np.linalg.norm(forces.sum(2),axis=-1)
            ti=int(np.argmax(norm.max(1)))
            peak=np.linalg.norm(forces[ti],axis=-1)
            heat=p['sense_heat']
            count=meta['sensors']['listen']['valid_samples']
            envelope=np.max(np.abs(snd.astype(float).reshape(120,-1)),axis=1).astype(int)
            return dict(id=r['id'],task=r['task'],row=n,n=r['n'],turn=f['turn']+1,success=r['success'],
              sim_s=round(meta['simulation_s'],3),sensors=v['sensors'],proprio=v['proprio'],byte_count=meta['raw_bytes'],
              substep=ti+1,substep_count=len(forces),substep_s=meta['sensors']['feel_contact']['sample_times_s'][ti],
              magnitudes=peak.round(5).tolist(),resultants=norm[ti].round(4).tolist(),
              envelope=envelope.tolist(),valid_samples=count,thermal_age_ms=v['sensors']['sense_heat']['age_ms'])
def gallery(kit):
    layout=np.loadtxt(kit/'kit/layout.csv',delimiter=',')
    assert layout.shape==(77,2)
    dest=ROOT/'docs/signals';dest.mkdir(exist_ok=True,parents=True)
    res=dict(layout=layout.tolist(),tasks=TASKS,datasets={})
    for phase,dataset in read(ROOT/'docs/study.json')['datasets'].items():
        p=DATA/(phase+'.json')
        ids={r['id'] for r in dataset['runs']}
        group={}
        for c in read(p)['plan']:
            if c['arm']!='A' or c['rep']!=1:continue
            folder=WORK/'runs'/c['id']
            if c['id'] in ids:
                assert (ROOT/'docs/traces'/(c['id']+'.json')).is_file()
                group[c['task']]=export_one(folder,dest)
        if dataset['summary']['complete']:assert set(group)==set(TASKS)
        if group:res['datasets'][phase]=group
        print(phase,len(group))
    save(dest/'gallery.json',res)
if __name__=='__main__':gallery(Path(sys.argv[1]) if len(sys.argv)>1 else WORK/'deps/Bench-Kit')
