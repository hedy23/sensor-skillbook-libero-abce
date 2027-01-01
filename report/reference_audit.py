from pathlib import Path
import json, csv, numpy as np, hashlib
from collections import Counter
def audit(base,protocol):
    root=Path(base)
    md=root/'reference/replay'
    checks={k.removeprefix('./'):h for h,k in (r.split(None,1) for r in (root/'SHA256SUMS').read_text(encoding='utf-8').splitlines())}
    def checked(p):
        assert hashlib.sha256(p.read_bytes()).hexdigest()==checks[p.relative_to(root).as_posix()]
        return p
    table=list(csv.DictReader(checked(md/'records.csv').read_text(encoding='utf-8').splitlines()))
    manifest={i['key']:i for i in json.loads(checked(md/'manifest.json').read_text(encoding='utf-8'))}
    extra=np.load(checked(md/'supplement.npz'))
    picked=[]
    for r in table:
        key=r['id'];k=r['code'] if r['group']=='LIBERO' else r['group']
        if key in extra:a=extra[key]
        else:
            with np.load(checked(root/'reference/stock_contact/traces'/(key+'.npz'))) as f:a=f['actions']
        assert a.shape==(int(r['actions']),3 if k=='M3L' else 7)
        assert np.isfinite(a).all() and len(a)==manifest[key]['steps']
        assert len(a)*(11 if k=='M3L' else 25)+1==int(r['samples'])==manifest[key]['samples']
        if k in protocol['tasks']:picked.append(dict(task=k,id=key,rows=len(a),axes=a.shape[1],substep_samples=int(r['samples'])))
    assert len(set(x['id'] for x in picked))==len(picked)==155
    for k,t in protocol['tasks'].items():assert [p['rows'] for p in picked if p['task']==k]==t['lengths']
    print(len(table),sum(int(r['actions']) for r in table),len(picked),sum(i['rows'] for i in picked),Counter(i['task'] for i in picked))
    return picked

if __name__=='__main__':
    import sys
    from protocol import read, ROOT, WORK
    res=audit(Path(sys.argv[1]) if len(sys.argv)>1 else WORK/'deps/Bench-Kit',read(ROOT/'data/protocol.json'))
    with (ROOT/'data/reference_lengths.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(res[0]));w.writeheader();w.writerows(res)
