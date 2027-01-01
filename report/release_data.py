"""Package only the audited experiment data, never the host or session logs."""
import argparse,csv,hashlib,json,os,re,shutil,sys,zipfile
from datetime import datetime,timezone
from pathlib import Path
from protocol import ROOT,WORK,read,digest,save,TASKS,compact
from stages import DATA
from verify import verify
from export import csvfile
GIB=1024**3
LIMIT=810*1024**2
NO_PRIVATE=re.compile(rb'(?i)(?:[a-z]:[\\/]+users[\\/]|/home/[^/]+/|github_pat_|gh[pours]_[A-Za-z0-9]{16}|sk-[a-zA-Z0-9_]{16}|bearer [a-z0-9_\-\.]{20}|api[_-]?key"|@sogang\.|chatgpt-account-id|authorization":|refresh_token|access_token|session_id|threadId|id_token)')
def assert_public(raw):
    assert NO_PRIVATE.search(raw) is None,'unapproved host data'
def collect(case):
    ep=case['id'];folder=WORK/'runs'/ep
    assert re.fullmatch(r'[a-zA-Z0-9]+-P?[0-9]{2}-[ABCE]',ep)
    rec=read(folder/'summary.json')
    assert rec['id']==ep
    files=[folder/i for i in ('summary.json','started.json','raw.zip','replay.mp4')]
    files.extend(sorted((folder/'turns').glob('*.json')))
    files.extend(sorted((folder/'inputs').glob('*.png')))
    assert all(p.resolve().is_relative_to(folder.resolve()) and p.is_file() and not p.is_symlink() for p in files)
    return files

def groups(cases,limit=LIMIT):
    # Keep episodes intact. Archives are self-contained files, not volumes.
    batch=[];size=0
    for case in cases:
        amount=sum(p.stat().st_size+1024 for p in collect(case))
        if batch and size+amount>limit:
            yield batch;batch=[];size=0
        assert amount<2*GIB-100000
        batch.append(case);size+=amount
    if batch:yield batch

def inspect_one(case,cfg):
    ep=case['id'];folder=WORK/'runs'/ep
    cached=WORK/'verified'/(ep+'.json')
    if cached.exists() and read(cached)['deep'] and read(cached)['summary']==digest(folder/'summary.json'):
        rec=read(folder/'summary.json')
    else:rec,_=verify(folder,case,cfg,True)
    assert rec['raw_sha']==digest(folder/'raw.zip') and rec['mp4_sha']==digest(folder/'replay.mp4')
    assert rec['caps']==cfg['caps'] and rec['arm']==case['arm'] and rec['task']==case['task']
    with zipfile.ZipFile(folder/'raw.zip') as z:
        for item in z.namelist():
            assert re.fullmatch(r'(?:contact-(?:raw|solver)\.npz|physics\.npz|observation_\d+\.npz|requests\.jsonl|terminal\.json)',item)
            if '.json' in item:assert_public(z.read(item))
    for p in collect(case):
        raw=p.read_bytes() if p.suffix=='.json' else None
        if raw is not None:
            assert_public(raw)
            if p.parent.name=='turns':
                record=json.loads(raw)
                assert set(record)=={'index','started','frame','fingerprint','prompt','reply'}
                assert set(record['reply'])<=set('wall_s usage receipt finished_utc response requested event_types block_turn wire_sha256 wire_images action failure'.split())
                assert set(record['reply']['event_types'])<=set(('userMessage','agentMessage','reasoning'))
                for name,hash_ in zip(record['frame']['images'],record['reply']['wire_images']):
                    assert re.fullmatch(r'\d+_[a-z_]+\.png',name) and hash_==digest(folder/'inputs'/name)
        if p.suffix=='.png':assert re.fullmatch(r'\d+_[a-z_]+\.png',p.name)
        yield p,p.relative_to(WORK).as_posix(),digest(p)

def package(cases,t,phase,cfg,out,part):
    name=f'{phase}-{t}-{part:02d}.zip'
    dest=out/name;temp=out/(name+'.partial')
    if dest.exists():
        with zipfile.ZipFile(dest) as z:
            assert json.loads(z.read('manifests/'+name+'.json'))['episodes']==[c['id'] for c in cases]
            assert z.testzip() is None
    else:
        manifest=dict(phase=phase,task=t,episodes=[c['id'] for c in cases],files={})
        with zipfile.ZipFile(temp,'w',allowZip64=True) as z:
            for c in cases:
                for p,relative,h in inspect_one(c,cfg):
                    meta=zipfile.ZipInfo(relative,date_time=(2027,1,1,0,0,0))
                    meta.compress_type=zipfile.ZIP_DEFLATED if p.suffix=='.json' else zipfile.ZIP_STORED
                    meta.external_attr=0o100644<<16
                    with p.open('rb') as src,z.open(meta,'w') as dst:
                        shutil.copyfileobj(src,dst,length=1024*1024)
                    manifest['files'][relative]=h
            meta=zipfile.ZipInfo('manifests/'+name+'.json',date_time=(2027,1,1,0,0,0))
            z.writestr(meta,compact(manifest)+'\n',compress_type=zipfile.ZIP_DEFLATED)
        assert temp.stat().st_size<2*GIB
        with zipfile.ZipFile(temp) as z:
            assert len(z.namelist())==len(manifest['files'])+1
            assert json.loads(z.read('manifests/'+name+'.json'))==manifest
            for rel,h in manifest['files'].items():
                with z.open(rel) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==h
        temp.replace(dest)
    d=dict(filename=dest.name,task=t,phase=phase,episodes=len(cases),bytes=dest.stat().st_size,
           sha256=digest(dest),ids=' '.join(c['id'] for c in cases))
    print(name,len(cases),round(d['bytes']/1e6,1),'MB',d['sha256'][:8],flush=True)
    return d

def pack(phase,out,subset=None):
    design=read(DATA/(phase+'.json'));entries=[];out.mkdir(exist_ok=True,parents=True)
    for t in TASKS:
        if subset and t not in subset:continue
        cases=[c for c in design['plan'] if c['task']==t]
        expected=12 if phase=='calibration' else 40
        assert len(cases)==expected
        for j,batch in enumerate(groups(cases),1):
            entries.append(package(batch,t,phase,design['tasks'][t],out,j))
    if not subset:
        assert sum(e['episodes'] for e in entries)==len(design['plan'])
        assert sorted(x for e in entries for x in e['ids'].split())==sorted(c['id'] for c in design['plan'])
        csvfile(ROOT/'docs/tables'/phase/'archives.csv',entries)
        check=out/(phase+'-SHA256SUMS.txt')
        check.write_bytes(''.join(r['sha256']+'  '+r['filename']+'\n' for r in entries).encode())
    return entries
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['calibration','main'])
    p.add_argument('--output',type=Path,default=ROOT/'releases')
    p.add_argument('--task',action='append',choices=TASKS.keys())
    p.add_argument('--check',metavar='ID')
    args=p.parse_args()
    if args.check:
        d=read(DATA/(args.phase+'.json'));case=next(c for c in d['plan'] if c['id']==args.check)
        items=list(inspect_one(case,d['tasks'][case['task']]))
        print(len(items),'files passed export checks')
    else:pack(args.phase,args.output,args.task)
