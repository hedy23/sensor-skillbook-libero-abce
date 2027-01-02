"""One finite, restartable 216+720 study. One scene at a time per lane."""
from drive import *
from protocol import ARMS,TASKS
from stages import DATA,freeze,plans
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from monitor import inhibit
from model_profile import cli_info
import queue,collections,contextlib

lock=threading.RLock()
stop=threading.Event()
halt=[];live={};summary={};pending=queue.Queue()
stage='calibration';total=collections.Counter();left=None;seq=0
seen_states={};start_time=time.time();last='초기 상태와 저장 공간 확인 중'
def metric():return {'n':0,'wins':[0]*4,'steps':0}
def update(ep,n,i,label):
    with lock:live[ep]=dict(n=n,i=i,at=time.time(),label=label)
def receipt(rec):
    with lock:
        total['calls']+=1
        for k,v in rec['reply']['usage'].items():total[k]+=v or 0
        total['turn_time']+=rec['reply']['wall_s']
def tick(final=None):
    with lock:
        by_arm=defaultdict(metric);by_task=defaultdict(lambda:defaultdict(metric))
        for r in summary.values():
            for g in (by_arm[r['arm']],by_task[r['task']][r['arm']]):
                g['n']+=1;g['steps']+=r['n']
                for j,k in enumerate(r['wins']):g['wins'][j]+=k
        active='   /   '.join(f"{k}  {v['n']}동작·{v['i']}응답" for k,v in sorted(live.items()))
        states=dict(phase=stage,time=time.time(),pid=os.getpid(),weekly=left,live=[x.split('-')[0] for x in live],
                    active=active,lanes=live,by_arm=by_arm,tasks=by_task,last=last,**total)
        save(WORK/'counts.json',states)
        if final:status=final
        elif halt:status={'state':'paused','detail':'진행 일시 중지 · '+halt[0]}
        else:
            status=dict(state='running',detail=f"{'기준 측정' if stage=='calibration' else '본실험'} 진행 중   ·   동시 실행 {len(live)}개   ·   실험별 영상과 센서 기록 저장")
        save(WORK/'status.json',status)

def guard(session):
    global left
    if stop.is_set():raise InterruptedError()
    if shutil.disk_usage(WORK).free < 3*1024**3:raise quota.Hold('storage_low')
    if (WORK/'pause').exists():raise quota.Hold('local_pause')
    watchdog=threading.Timer(45,session.proc.kill);watchdog.start()
    try:value=quota.remaining(session.rpc('account/rateLimits/read',{'excludeResetCreditDetails':True}))
    finally:watchdog.cancel()
    left=value
    quota.check(value)

def log_error(ep):
    with lock:
        with (WORK/'errors.log').open('a',encoding='utf8') as f:
            f.write(utc()+' '+ep+'\n'+traceback.format_exc()+'\n')
def pause(reason):
    with lock:
        halt.append(reason);stop.set()

def store_ep(r):
    global last
    with lock:
        assert seen_states.setdefault(r['scene'],r['init_sha'])==r['init_sha'],'initial state mismatch'
        assert r['phase']==stage
        summary[r['id']]=r
        last=f"최근 완료   {r['id']}   {TASKS[r['task']][1]}   ·   {r['n']}동작   ·   {'성공' if r['success'] else '실패'}"
        live.pop(r['id'],None)

def lane(index):
    while not stop.is_set():
        try:items=pending.get_nowait()
        except queue.Empty:return
        for ep in items:
            if stop.is_set():return
            if ep in summary:continue
            for attempt in range(3):
                try:
                    row=run(ep,update,stop,receipt,guard)
                    store_ep(row);break
                except InterruptedError:
                    if stop.is_set():return
                    log_error(ep);pause('통신 중단 '+ep);return
                except quota.Hold as exc:
                    log_error(ep);pause(str(exc));return
                except BaseException as exc:
                    log_error(ep)
                    if attempt==2 or isinstance(exc,AssertionError):
                        pause(ep+' '+type(exc).__name__);return
                    update(ep,0,0,'통신 재연결')
                    if stop.wait(8*(attempt+1)):return

def phase(name,lanes):
    global stage,last
    stage=name;d=read(DATA/(name+'.json'))
    assert d['phase']==name
    if name=='calibration':assert plans(read(DATA/'protocol.json'))==d
    summary.clear();live.clear();total.clear()
    families=defaultdict(list)
    first=defaultdict(list)
    for case in d['plan']:
        ep=case['id'];folder=WORK/'runs'/ep
        for path in sorted((folder/'turns').glob('*.json')):receipt(read(path))
        if (folder/'summary.json').exists():store_ep(read(folder/'summary.json'))
        else:
            families[case['scene']].append(ep)
            if (folder/'started.json').exists():first[case['scene']].append(ep)
    for scene in [*first,*[k for k in families if k not in first]]:pending.put(families[scene])
    tick()
    with ThreadPoolExecutor(max_workers=lanes) as pool:
        handles=[pool.submit(lane,i) for i in range(lanes)]
        while True:
            tick()
            if all(h.done() for h in handles):break
            for h in handles:
                if h.done() and h.exception():pause('실행기 확인 필요')
            time.sleep(3)
        for h in handles:h.result()
    if halt:
        live.clear();tick();return False
    assert len(summary)==len(d['plan'])
    tick()
    return True

def launch(lanes):
    global left
    left=quota.check(quota.read())
    names=['drive.py','session_policy.py','runner.py','encode.py','protocol.py','schema.json','policy.txt','model_profile.py','launch.sh','stages.py']
    protocol={k:digest(REPORT/k) for k in names}
    version=cli_info(cli_path())
    p=DATA/'implementation.json'
    if p.exists():
        expected=dict(read(p)['files'])
        if (DATA/'maintenance.json').exists():
            checks=read(DATA/'maintenance.json')
            assert checks['admission']==digest(REPORT/'admit.py')
            changes=checks['changes']
            for name,record in changes.items():
                assert name in ('drive.py','launch.sh','runner.py') and record['old']==expected[name]
                expected[name]=record['new']
        assert expected==protocol,'implementation changed'
    else:save(p,dict(utc=utc(),files=protocol,cli=version,model=MODEL,effort=EFFORT))
    if not phase('calibration',lanes):return
    freeze()
    # Reopening a study must keep the original calibration-to-main timestamp.
    marker=WORK/'calibration-complete.json'
    frozen=digest(DATA/'main.json')
    if marker.exists():
        assert read(marker)['main_sha256']==frozen,'changed main allocation'
    else:
        save(marker,{'finished_utc':utc(),'main_sha256':frozen})
    if not phase('main',lanes):return
    tick(dict(state='packing',detail='기준 측정 216회와 본실험 720회 완료 · 기록 대조 및 공개 준비'))

if __name__=='__main__':
    lanes=int(sys.argv[1]) if len(sys.argv)>1 else 5
    WORK.mkdir(exist_ok=True,parents=True)
    with (WORK/'study.lock').open('a+b') as mutex:
        mutex.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(mutex.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(mutex,fcntl.LOCK_NB|fcntl.LOCK_EX)
        inhibit(True)
        try:
            save(WORK/'host.json',dict(pid=os.getpid(),utc=utc(),lanes=lanes))
            launch(lanes)
        except BaseException as err:
            log_error('host');pause(type(err).__name__);tick();raise
        finally:inhibit(False)
