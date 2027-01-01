"""Single-episode trusted simulator. Only 'view' and numbered PNGs enter the policy."""
import sys,os,json,zipfile,subprocess,hashlib,tempfile,time,math
from pathlib import Path
import numpy as np
from protocol import WORK,ROOT,CHANNELS,compact,read,save,digest,points
from encode import prop,encode
sys.path[:0]=[os.getcwd(),str(Path.cwd()/'extras')]

def construct(case,cfg,out):
    t,a,kw=case['task'],case['arm'],case['init']
    common=dict(contract=True,fixed=cfg['fixed'] if a=='B' else None)
    if t=='M3L':
        from m3l_interface import Session
        return Session(mode=a,fmt='skillbook77',out=out,**common,**kw)
    from kit.bridge import Episode
    extra={'domain':'lab'} if t=='lab' else {'domain':'bowls'} if t=='Heat' else {'domain':'stock','view_b':'high_left','code':t}
    return Episode(protocol=a,directory=out,touch_format='skillbook77',geometry=cfg['geometry'],**extra,**common,**kw)

def calibration(e,t):
    if t=='M3L':
        return e.b.mj_data.cam_xpos[0].copy()*1000,e.b.mj_data.cam_xmat[0].copy().reshape(3,3),float(e.b.sim.cam_fovy[0]),30
    if t in ('Heat','lab'):return np.array([0,90,1750]),np.array([[0,-1,0],[1,0,0],[0,0,1]]),44,950
    c=e.v.d.camera('agentview')
    return c.xpos.copy()*1000,c.xmat.copy().reshape(3,3),float(e.v.m.camera('agentview').fovy[0]),(40 if t in ('O1','O2') else 950)

def decision(cmd,arm,m3,seen,done,remaining):
    if not isinstance(cmd,dict):return 'invalid JSON'
    op=cmd.get('op');after=cmd.get('sensors') or []
    if not isinstance(after,list) or any(k not in CHANNELS for k in after) or len(set(after))!=len(after):return 'unknown or duplicate sensor'
    if op=='observe':
        if arm not in 'CE' or len(after)!=1:return 'observe requires C or E and exactly one channel'
        if after[0] in seen:return 'already observed at current row'
        return
    if op=='move':
        if done or remaining<=0:return 'no motion remains'
        if after and arm!='E':return 'only E can append sensors to move'
        if type(cmd.get('steps'))!=int or not 1<=cmd['steps']<=60:return 'steps must be 1..60'
        xyz=cmd.get('xyz_mm')
        if not isinstance(xyz,list) or len(xyz)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) for x in xyz):return 'use one xyz target in mm'
        if m3:
            if not (-200<=xyz[0]<=200 and -200<=xyz[1]<=200 and -120<=xyz[2]<=300):return 'xyz outside M3L range'
        else:
            if any(type(cmd.get(k) or 0) not in (int,float) or not math.isfinite(cmd.get(k) or 0) for k in ('yaw_deg','pitch_deg')):return 'invalid angles'
            if cmd.get('grip') not in ('open','close','keep'):return 'grip missing'
        return
    if op not in ('finish','give_up') or after:return 'use move, observe, finish or give_up'
    if cmd.get('estimate') is not None and type(cmd['estimate'])!=int:return 'use integer for estimate'

def targets(cmd,m3,grip):
    xyz=np.asarray(cmd['xyz_mm'],dtype=float)/1000
    if m3:
        u=np.clip((xyz-[0.,0.,.09])/[.2,.2,.21],-1.,1.)
        return lambda p:u,grip
    from kit.policy import control,R
    rot=R.from_euler('y',cmd.get('pitch_deg') or 0,degrees=True)*R.from_euler('z',cmd.get('yaw_deg') or 0,degrees=True)*R.from_quat([1,0,0,0])
    grip={'open':-1.,'close':1.,'keep':grip}[cmd['grip']]
    return lambda p:control({k:np.asarray(v) for k,v in p.items()},rot,xyz,grip),grip

def movie(frames,path,stride,dt):
    h,w=frames[0].shape[:2]
    fps=1/(dt*stride)
    # One ending frame held for reading, unrelated to the control clock.
    args=['ffmpeg','-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{w}x{h}',
          '-framerate',str(fps),'-i','-','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-threads','1','-movflags','+faststart','-y',str(path)]
    subprocess.run(args,check=True,input=np.stack(frames+[frames[-1]]*math.ceil(fps)).tobytes())

def send(x):
    print('@@'+compact(x),flush=True)

def roll(case,cfg,folder,scratch):
    t=case['task'];a=case['arm'];m3=t=='M3L';cap=cfg['caps'][-1]
    raw=scratch/'raw';imgs=folder/'inputs';imgs.mkdir(exist_ok=True,parents=True)
    n=errors=streak=turn=0;frames=[];states=[];seen=set();grip=-1.;why=None
    stride=8 if m3 else 4
    counters={k:0 for k in CHANNELS};byte_count=0;rows=0
    with construct(case,cfg,raw) as e,(raw/'requests.jsonl').open('w',encoding='utf8') as log:
        # Drop temporary XML/model allocations before the first observation.
        # No scene, random number generator, simulator or model input is modified.
        import gc,ctypes
        gc.collect()
        release=getattr(ctypes.CDLL(None),'malloc_trim',None)
        if release:release(0)
        cam=calibration(e,t)
        data=e.b.mj_data if m3 else e.v.d
        def record():
            v=np.hstack([data.qpos,data.qvel,data.ctrl]).astype('<f8')
            assert np.isfinite(v).all()
            states.append(v)
        def frame(xs):
            b=xs.get('look_left')
            if b is None:
                # Renderer used for offline viewer only. Never included with policy packets.
                if m3:
                    from m3l_acquire import rgb
                    b=rgb(e.e)
                else:b=e.v.read('look_left')
            frames.append(b.copy())
        def handle(req):
            nonlocal n,byte_count,rows
            pub,xs=e.handle(req)
            op=req['op']
            if op=='move':
                n+=1;seen.clear()
            exp=CHANNELS if a=='A' else cfg['fixed'] if a=='B' else req.get('observe_after',[])
            if op=='observe':exp=[req['name']]
            if op in ('finish','give_up'):exp=[]
            assert set(xs)==set(exp) and not (seen & set(xs)) and set(xs)==set(pub['sensors'])
            assert abs(pub['simulation_s']-cfg['dt']*n)<.00001 and pub['id']==rows
            assert n<=cap and int(pub['raw_bytes'])==sum(x.nbytes for x in xs.values())
            seen.update(xs)
            rows+=1
            for k in xs:counters[k]+=1
            byte_count+=int(pub['raw_bytes'])
            if op in ('begin','move'):
                record()
                if n%stride==0:frame(xs)
            if op in ('finish','give_up') and n%stride:frame({})
            log.write(compact(dict(turn=turn,n=n,request=req,response=pub))+'\n')
            return pub,xs
        pub,xs=handle({'op':'begin'})
        init_sha=hashlib.sha256(states[0].tobytes()).hexdigest()
        context={'instruction':pub['instruction'],'profile':cfg['group'],'mode':a,'fixed':cfg['fixed'] if a=='B' else [],
                 'max_rows':cap,'dt_ms':round(cfg['dt']*1000),'thermal_informative':pub['thermal_informative']}
        if not m3:context.update(surface_z_mm=0 if t in ('O1','O2') else 900)
        err=None
        while True:
            paths=[]
            def sink(k,buf):
                path=imgs/f'{turn:04d}_{k}.png'
                path.write_bytes(buf);paths.append(path.name)
                return len(paths)
            sensors=encode(pub,xs,cam,sink)
            view={'rows_used':n,'rows_left':cap-n,'proprio':prop(pub['proprio']),'sensors':sensors}
            if pub.get('terminated'):view['terminated']=True
            if err:view['invalid']=err
            if a in 'CE':view['already_read']=sorted(seen)
            if not m3:view['grip_command']='close' if grip==1 else 'open'
            log.flush()
            send(dict(view=view,context=context,images=paths,init_sha=init_sha,turn=turn))
            line=sys.stdin.readline()
            if not line:raise EOFError('controller disconnected')
            cmd=json.loads(line);turn+=1
            err=decision(cmd,a,m3,seen,pub.get('terminated'),cap-n)
            if err:
                streak+=1;errors+=1;xs={};pub={**pub,'sensors':{}}
                if streak<5:continue
                cmd={'op':'give_up'};why='five_consecutive_invalid'
            else:streak=0
            op=cmd['op']
            if op=='observe':
                pub,xs=handle(dict(op='observe',name=cmd['sensors'][0]))
            elif op=='move':
                fn,grip=targets(cmd,m3,grip)
                count=min(cap-n,cmd['steps'])
                for i in range(count):
                    req=dict(op='move',actions=[fn(pub['proprio']).tolist()])
                    if a=='E' and i==count-1 and cmd.get('sensors'):req['observe_after']=cmd['sensors']
                    pub,xs=handle(req)
                    if pub.get('terminated'):break
            else:
                req={'op':op}
                if t=='lab' and cmd.get('estimate') is not None:req['estimate']=cmd['estimate']
                pub,xs=handle(req);why=why or op
                success=int(pub['success'])
                if not m3:save(raw/'terminal.json',e.score)
                break
    assert len(states)==n+1
    np.savez_compressed(raw/'physics.npz',qpos_qvel_ctrl=np.stack(states),widths=[len(data.qpos),len(data.qvel),len(data.ctrl)])
    out=scratch/'run.zip'
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for name in sorted(raw.iterdir()):z.write(name,name.name)
    with zipfile.ZipFile(out) as z:assert z.testzip() is None
    import shutil
    shutil.copyfile(out,folder/'raw.partial')
    assert digest(out)==digest(folder/'raw.partial')
    (folder/'raw.partial').replace(folder/'raw.zip')
    movie(frames,folder/'replay.mp4',stride,cfg['dt'])
    return dict(id=case['id'],scene=case['scene'],task=t,arm=a,rep=case['rep'],n=n,caps=cfg['caps'],success=success,
                wins=points(success,n,cfg['caps']),stop=why,invalid=errors,turns=turn,rows=rows,signals=counters,raw_bytes=byte_count,
                init_sha=init_sha,raw_sha=digest(folder/'raw.zip'),mp4_sha=digest(folder/'replay.mp4'),stride=stride)

def main():
    from stages import load_stage
    cfg=read(ROOT/'data/protocol.json') if '--check' in sys.argv else load_stage(sys.argv[1])
    item=next(p for p in cfg['plan'] if p['id']==sys.argv[1])
    check='--check' in sys.argv
    if check:
        item=dict(item,init={**item['init']})
        item['init'].update({'seed':92123} if 'seed' in item['init'] else {'layout':0})
    folder=WORK/('smoke' if check else 'runs')/item['id']
    if not check and (folder/'summary.json').exists():raise RuntimeError('sealed episode')
    with tempfile.TemporaryDirectory(prefix='abce-') as d:
        out=roll(item,cfg['tasks'][item['task']],folder,Path(d))
        send({'result':out})
if __name__=='__main__':main()
