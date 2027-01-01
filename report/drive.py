"""Host driver. A single stateless simulator connection and isolated model history per trial."""
import os,sys,time,subprocess,json,threading,shutil,tempfile,hashlib,traceback,contextlib
from datetime import datetime,timezone
from pathlib import Path
from protocol import ROOT,WORK,read,save,digest,compact
from session_policy import Session
from model_profile import cli_path,MODEL,EFFORT
import quota
from stages import load_stage
REPORT=ROOT/'report'
def utc():return datetime.now(timezone.utc).isoformat()
def spawn(args,**kw):
    return subprocess.Popen(args,cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),**kw)
def sim(episode,log,check=False):
    cmd=['bash','report/launch.sh',episode]+(['--check'] if check else [])
    if os.name=='nt':cmd=['wsl.exe','-d',os.getenv('WSL_DISTRO','Ubuntu-20.04'),'--exec']+cmd
    return spawn(cmd,stderr=log)
def receive(p,log):
    def kill():
        if p.poll() is None:p.kill()
    watchdog=threading.Timer(900,kill)
    watchdog.start()
    try:
        for line in iter(p.stdout.readline,b''):
            if line.startswith(b'@@'):return json.loads(line[2:])
            log.write(line)
        raise RuntimeError('simulator closed before reply')
    finally:watchdog.cancel()
def push(p,obj):
    p.stdin.write(compact(obj).encode('utf-8')+b'\n');p.stdin.flush()

def fingerprint(frame,imgs):
    return hashlib.sha256(compact([frame,*[digest(p) for p in imgs]]).encode()).hexdigest()
def context(frame,history,first):
    msg={}
    if first:
        msg['episode']=frame['context']
        if history:
            msg['recovered_history']=history[-10:]
    msg['latest_observation']=frame['view']
    return compact(msg)
def prior(rec):
    v=rec['frame']['view']
    # No attachment placeholders for images absent from a reconstructed context.
    def clean(x):
        if isinstance(x,dict):return {k:clean(v) for k,v in x.items() if k!='attachment'}
        if isinstance(x,list):return list(map(clean,x))
        return x
    return {'observation':clean(v),'action':rec['reply'].get('action',{})}

def run(episode,update,stop,handle_reply,guard):
    folder=WORK/'runs'/episode
    if (folder/'summary.json').exists():return read(folder/'summary.json')
    (folder/'turns').mkdir(exist_ok=True,parents=True)
    user=load_stage(episode)
    case=next(c for c in user['plan'] if c['id']==episode)
    start=folder/'started.json'
    if not start.exists():save(start,{'utc':utc(),'case':case,'phase':user['phase']})
    assert read(start)['case']==case
    history=[];proc=None;s=None
    try:
        with (folder/'sim.log').open('ab',buffering=0) as log,tempfile.TemporaryDirectory(prefix='skillbook-model-') as isolated,contextlib.ExitStack() as cleanup:
            cleanup.callback(lambda:s.close() if s is not None else None)
            update(episode,0,0,'초기화')
            proc=sim(episode,log)
            while True:
                frame=receive(proc,log)
                if 'result' in frame:
                    final=frame['result']
                    assert proc.wait(timeout=120)==0 and final['turns']==len(history)
                    assert final['id']==episode and final['raw_sha']==digest(folder/'raw.zip') and final['mp4_sha']==digest(folder/'replay.mp4')
                    assert not (folder/'turns'/f'{len(history):04}.json').exists()
                    final.update(started=read(start)['utc'],finished=utc(),phase=user['phase'])
                    save(folder/'summary.json',final)
                    return final
                i=frame['turn'];assert i==len(history)
                v=frame['view']
                images=[folder/'inputs'/p for p in frame['images']]
                sig=fingerprint(frame,images)
                path=folder/'turns'/f'{i:04d}.json'
                if path.exists():
                    rec=read(path)
                    assert rec['fingerprint']==sig,'deterministic restoration mismatch'
                    update(episode,v['rows_used'],i,'복원')
                else:
                    if stop.is_set():raise InterruptedError('coordinated pause')
                    update(episode,v['rows_used'],i,'응답 대기')
                    if s is None:s=Session(isolated,cli_path())
                    guard(s)
                    wire=context(frame,history,s.count==0)
                    if stop.is_set():raise InterruptedError('coordinated pause')
                    stamp=utc()
                    timer=threading.Timer(1200,s.proc.kill);timer.start()
                    try:reply=s.step(wire,images,REPORT)
                    finally:timer.cancel()
                    rec=dict(index=i,started=stamp,frame=frame,fingerprint=sig,prompt=wire,reply=reply)
                    save(path,rec)
                    handle_reply(rec)
                    if reply['usage']['input_tokens']>100000:
                        s.close();s=None
                history.append(prior(rec))
                action=rec['reply'].get('action',{})
                update(episode,v['rows_used'],i+1,'시뮬레이션' if action.get('op')=='move' else '관측·판정')
                push(proc,action)
    finally:
        if s and s.proc.poll() is None:s.close()
        if proc:
            try:proc.stdin.close()
            except (OSError,ValueError):pass
            try:proc.wait(timeout=30)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=20)
            proc.stdout.close()

if __name__=='__main__':
    test=sys.argv[1]
    # Protocol transport smoke test, never invokes the policy or writes study rows.
    with (WORK/'smoke'/'transport.log').open('ab') as log:
        p=sim(test,log,True)
        f=receive(p,log);print(f['context'])
        push(p,dict(op='give_up'));print(receive(p,log)['result']['n']);assert not p.wait(timeout=30)
