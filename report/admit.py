"""Linux-only admission control for memory-intensive, headless simulator startups."""
from pathlib import Path
import fcntl,os,sys,time,json
home=Path(os.environ['S_HOME'])
runtime=home/'admission'
runtime.mkdir(exist_ok=True)
def room():
    m={k.split(':')[0]:int(k.split()[1]) for k in Path('/proc/meminfo').read_text().splitlines() if k.startswith(('MemAvailable:','SwapFree:'))}
    return (m['MemAvailable']+m['SwapFree'])//1024
def pss(pid):
    try:
        return sum(int(k.split()[1]) for k in Path(f'/proc/{pid}/smaps_rollup').read_text().splitlines() if k.startswith(('Pss:','SwapPss:')))//1024
    except OSError:return None
def enter(task):
    need={'M3L':630,'G3':1720,'T1':2220,'T2':2220,'T3':2220,'Heat':2420,'lab':2230,'O1':1900,'O2':1900}.get(task,2130)
    with (runtime/'gate').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        begin=time.monotonic()
        while True:
            now=time.monotonic()
            pending=0
            for prev in runtime.glob('*.json'):
                inf=json.loads(prev.read_text())
                size=pss(inf['pid'])
                if size is None or now-inf['time']>60 or now<inf['time']:
                    prev.unlink()
                else:pending+=max(0,inf['need']-size)
            if room()-pending>need+210:break
            time.sleep(1)
        pid=os.getpid()
        (runtime/f'{pid}.json').write_text(json.dumps(dict(time=now,pid=pid,need=need)))
        print(f'Admission waited {now-begin:.2f}s, free including swap {room()} MiB',file=sys.stderr,flush=True)
def boundary(ep):
    # Let an older Windows host finish its active trials before a maintenance handoff.
    # The gate precedes simulator creation and is scoped to one specific host process.
    work=Path(os.environ['ROOT'])/'work'
    gate=work/'handover.json'
    if not gate.exists():return
    command=json.loads(gate.read_text(encoding='utf-8-sig'))
    if command['pid']!=json.loads((work/'host.json').read_text(encoding='utf-8-sig'))['pid']:return
    (work/'standby'/f'{ep}.json').write_text(json.dumps(dict(pid=os.getpid(),host=command['pid'],time=time.time())))
    while time.time()<command['until']:
        if (work/'release-old-host').exists():sys.exit(75)
        if not gate.exists():return
        time.sleep(1)
if __name__=='__main__':
    if '--check' not in sys.argv:boundary(sys.argv[2])
    enter(sys.argv[2].split('-')[0])
    os.execv(sys.executable,[sys.executable,'-u',*sys.argv[1:]])
