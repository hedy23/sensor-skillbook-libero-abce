"""Fixed deterministic adapter from permitted packets to model-visible PNGs and numbers."""
import numpy as np, cv2
from pathlib import Path
from protocol import CHANNELS

def rounds(a,d=2):return np.round(np.array(a,dtype=float),d).tolist()
def prop(p):
    if 'm3l' in p:
        x=np.array(p['m3l'])
        return {'xyz_mm':rounds(1000*x[:3]),'yaw_rad':round(float(x[3]),4),'finger_distance_mm':round(float(1000*x[4]),2)}
    return {'xyz_mm':rounds(1000*np.array(p['robot0_eef_pos'])),
            'quat_xyzw':rounds(p['robot0_eef_quat'],4),
            'gap_mm':round(float(1000*np.abs(np.subtract(*p['robot0_gripper_qpos']))),2)}

def upsample(rgb,width):
    h,w=rgb.shape[:2]
    return cv2.resize(np.ascontiguousarray(rgb),(width,round(width*h/w)),interpolation=cv2.INTER_CUBIC)

def with_scale(rgb,cam):
    # The overlay contains only the static camera calibration and a hypothetical horizontal plane.
    base=upsample(rgb,512); h,w=base.shape[:2]
    c,axes,vfov,z=cam
    f=.5*h/np.tan(np.radians(vfov/2))
    overlay=base.copy()
    def pix(x,y):
        u,v,t=(np.asarray([x,y,z])-c)@axes
        if t>=-10:return None
        return int(round((w-1)/2-f*u/t)),int(round((h-1)/2+f*v/t))
    pitch=10 if z==30 else 50
    for x in range(-9*pitch,9*pitch+1,pitch):
        for y in range(-11*pitch,11*pitch+1,pitch):
            p=pix(x,y)
            if p is None:continue
            i,j=p
            if i<1 or j<1 or i>=w-1 or j>=h-1:continue
            color=(90,253,232) if x and y else (255,217,48)
            cv2.drawMarker(overlay,p,(13,24,30),cv2.MARKER_CROSS,7,3)
            cv2.drawMarker(overlay,p,color,cv2.MARKER_CROSS,7,1)
            if x%(pitch*2)==0 and y%(pitch*2)==0:
                for wid,clr in ((3,(5,13,20)),(1,color)):
                    cv2.putText(overlay,f'{x//10},{y//10}',(i+2,j-4),cv2.FONT_HERSHEY_SIMPLEX,.35,clr,wid,cv2.LINE_AA)
    raw=upsample(rgb,320)
    return np.hstack([cv2.copyMakeBorder(raw,0,h-raw.shape[0],0,0,cv2.BORDER_CONSTANT,value=(17,25,35)),overlay])

def heat_read(a):
    cold=np.unravel_index(a.argmin(),a.shape);hot=np.unravel_index(a.argmax(),a.shape)
    # Include extrema as well as region centres. Input is apparent temperature, not the simulator label.
    def point(v,u):return [int(u),int(v),round(float(a[v,u]),2)]
    out={'min_max_uvC':[point(*cold),point(*hot)],'median_C':round(float(np.median(a)),2)}
    mask=np.uint8(abs(a-22)>.9)
    n,cc,stats,centres=cv2.connectedComponentsWithStats(mask)
    out['patches_uv_meanC_pixels']=[]
    for j in sorted(range(1,n),key=lambda k:-stats[k,-1])[:8]:
        out['patches_uv_meanC_pixels'].append([*rounds(centres[j],1),round(float(a[cc==j].mean()),2),int(stats[j,-1])])
    return out

def encode(pub,payload,cam,sink):
    # sink receives PNG bytes only for channels actually returned by the contract.
    assert set(pub['sensors'])==set(payload)
    report={}
    for k in CHANNELS:
        if k not in payload:continue
        a=payload[k]
        one={'age_ms':round(pub['sensors'][k]['age_s']*1000,2)}
        img=None
        if k.startswith('look_'):
            if k=='look_left' and cam is not None:
                img=with_scale(a,cam)
                one.update(grid_plane_z_mm=cam[-1],grid_labels='x,y in cm')
            else:img=upsample(a,384)
        elif k=='measure_depth':
            z=a[a>0]
            one.update(depth_mm_p5_50_95=rounds(np.percentile(z,[5,50,95]),0) if len(z) else None)
            b=np.clip(255.-a.astype(float)*.35,10,255).astype('uint8')
            b[a==0]=0
            img=upsample(cv2.cvtColor(b,cv2.COLOR_GRAY2RGB),288)
        elif k=='feel_contact':
            v=a.astype(float).sum(2)
            assert v.shape[1:]==(2,3)
            one.update(last_LR_xyz_N=rounds(v[-1]),peak_LR_norm_N=rounds(np.linalg.norm(v,axis=2).max(0)))
        elif k=='sense_heat':
            one.update(heat_read(a))
            b=np.clip(128+(a.astype(float)-22)*8,0,255).astype('uint8')
            img=cv2.cvtColor(cv2.applyColorMap(cv2.resize(b,(256,192),interpolation=cv2.INTER_NEAREST),cv2.COLORMAP_INFERNO),cv2.COLOR_BGR2RGB)
        elif k=='listen':
            val=a.astype(float).ravel()
            one.update(peak_int16=int(np.abs(val).max()) if len(val) else 0,rms=round(float(np.sqrt(np.mean(val**2))),2) if len(val) else 0.)
        else:raise ValueError(k)
        if img is not None:
            ok,buf=cv2.imencode('.png',cv2.cvtColor(img,cv2.COLOR_RGB2BGR))
            assert ok
            one['attachment']=sink(k,bytes(buf))
        report[k]=one
    return report
