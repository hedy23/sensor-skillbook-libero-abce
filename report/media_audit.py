"""Decode each video once and check it against its simulator clock. Requires ffprobe."""
import argparse,datetime,subprocess,json,math,wave,csv
from fractions import Fraction
from protocol import ROOT,read,digest,save
def check(phase):
    doc=ROOT/'docs';site=read(doc/'study.json')
    ds=site['datasets'][phase];recs=ds['runs'];table=doc/'tables'/phase
    with (table/'episodes.csv').open(encoding='utf-8-sig') as f:by_id={r['id']:r for r in csv.DictReader(f)}
    assert len(recs)==len(by_id)
    output=[];pictures=0
    for r in recs:
        ep=r['id'];f=doc/'films'/(ep+'.mp4');h=digest(f)
        assert h==by_id[ep]['mp4_sha']
        cmd=['ffprobe','-v','error','-threads','1','-count_frames','-show_entries','stream=codec_name,width,height,nb_read_frames,r_frame_rate:format=duration','-of','json',str(f)]
        result=subprocess.run(cmd,capture_output=True,check=True,timeout=90)
        assert not result.stderr,(ep,result.stderr[:256])
        probe=json.loads(result.stdout);stream,=probe['streams']
        dt=ds['config'][r['task']]['dt']
        fps=1/(r['stride']*dt)
        expected=1+math.ceil(r['n']/r['stride'])+math.ceil(fps)
        assert abs(float(Fraction(stream['r_frame_rate']))-fps)<1e-4,(ep,stream,fps)
        assert int(stream['nb_read_frames'])==expected and stream['codec_name']=='h264'
        assert abs(float(probe['format']['duration'])-expected/fps)<.01
        trace=read(doc/'traces'/(ep+'.json'))
        assert trace['id']==ep and len(trace['steps'])==r['turns'] and len(trace['pad_N'])==r['n']+1
        output.append(dict(id=ep,frames=expected,width=stream['width'],height=stream['height'],fps=stream['r_frame_rate'],duration_s=probe['format']['duration'],sha256=h))
        if len(output)%50==0:print(phase,len(output),flush=True)
    gal=read(doc/'signals/gallery.json')
    for t,meta in gal['datasets'][phase].items():
        ep=meta['id'];assert ep in by_id and ep.endswith('01-A')
        path=doc/'signals'/ep
        assert len(list(path.glob('*.png')))==5
        for f in path.glob('*.png'):
            assert f.read_bytes()[:8]==b'\x89PNG\r\n\x1a\n';pictures+=1
        with wave.open(str(path/'listen.wav'),'rb') as wav:
            assert wav.getframerate()==48000 and wav.getnchannels()==1 and wav.getnframes()==12000 and wav.getsampwidth()==2
        assert all(len(p)==77 for p in meta['magnitudes']) and len(meta['magnitudes'])==2
    if ds['summary']['complete']:assert pictures==90
    with (table/'media.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
    print('decoded',phase,len(output),'MP4s',sum(r['frames'] for r in output),'frames',pictures,'PNG inputs')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=('calibration','main'))
    check(parser.parse_args().phase)
