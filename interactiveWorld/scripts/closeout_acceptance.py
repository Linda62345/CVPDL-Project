"""Closeout acceptance for one pipeline run (docs/CLOSEOUT_PLAN_V20.md).

    python3 scripts/closeout_acceptance.py --run runtime/closeout_20261223/r1 --scope docs/closeout_scope_v20.json

Per photo: built, stable at rest, push moves the object, interaction (>=2 dynamic), standard-size
error, and image agreement (world objects projected into the photo vs automatic detections).
Writes <run>/acceptance/{acceptance.json, acceptance.md, overlays/<name>.jpg}. The overlays are for
the manual check (major objects missing / extra) and are not scored automatically.
"""
import argparse,json,subprocess
from pathlib import Path
import numpy as np,cv2

ROOT=Path(__file__).resolve().parents[1];VENDOR=ROOT/'vendor/cannon-es.mjs'
import sys;sys.path.insert(0,str(ROOT))
from compiler.metric_scale import SIZE_PRIORS
IGNORE={'support','board','board_top','board_frame','water','reflection','rail','structure','agent','rope','fixture'}

def project(P,cam):
    P=np.atleast_2d(P)-np.array(cam['position']);B=np.array([cam['right'],cam['down'],cam['forward']]);q=P@B.T
    return q[:,:2]/np.maximum(q[:,2:],1e-6)*cam['focal_px']+np.array(cam['image_size'])/2,q[:,2]

def silhouette(o,cam,shape):
    m=np.zeros(shape,'uint8');p=np.array(o['position'],float)
    if o.get('shape')=='sphere':
        uv,z=project(p,cam);r=cam['focal_px']*o['radius']/max(z[0],1e-6);cv2.circle(m,tuple(np.rint(uv[0]).astype(int)),max(1,int(round(r))),1,-1)
    else:
        sx,sy,sz=[v/2 for v in o['size']];yaw=o.get('yaw',0);c,s=np.cos(yaw),np.sin(yaw)
        corners=np.array([[x,y,z] for x in(-sx,sx) for y in(-sy,sy) for z in(-sz,sz)])
        if o.get('quaternion'):
            x,y,z,w=o['quaternion'];R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        else:R=np.array([[c,-s,0],[s,c,0],[0,0,1]])
        uv,z=project(corners@R.T+p,cam)
        if (z>0).all():cv2.fillConvexPoly(m,cv2.convexHull(np.rint(uv).astype('int32')),1)
    return m.astype(bool)

def iou(a,b):return np.count_nonzero(a&b)/max(np.count_nonzero(a|b),1)

p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--scope',type=Path,required=True);a=p.parse_args()
scope=json.loads(a.scope.read_text());out=a.run/'acceptance';(out/'overlays').mkdir(parents=True,exist_ok=True);rows=[]
names=sorted(d.name for d in (a.run/'perceived').iterdir() if d.is_dir())
for n in names:
    key=n.lstrip('_');r=dict(name=key,in_scope=key not in scope['excluded'],exclusion=scope['excluded'].get(key));final=a.run/'worlds'/f'{n}_v19'/'world.json'
    r['built']=final.exists()
    rgb=cv2.imread(str(a.run/'perceived'/n/'assets/original.jpg'))
    if r['built']:
        w=json.loads(final.read_text());raw=json.loads((a.run/'worlds'/n/'world.json').read_text());cam=w['camera']
        res=subprocess.run(['node',ROOT/'scripts/push_probe.mjs',final,VENDOR],capture_output=True,text=True);probe=json.loads(res.stdout.strip().splitlines()[-1]) if res.stdout.strip() else dict(pass_=False,error=res.stderr[-300:])
        r.update(dynamic=probe.get('dynamic'),stable=probe.get('stable'),push_moves=probe.get('push_moves'),interaction=probe.get('interaction'),fell=probe.get('fell_below_support'),labels=sorted({o['label'] for o in w['objects'] if o.get('mass',0)>0}))
        # standard size
        ev=raw.get('metric_scale',{}).get('evidence') or []
        if ev:
            prior=float(np.median([e['prior_diameter_m'] for e in ev]));d=[2*o['radius'] for o in w['objects'] if o.get('shape')=='sphere']
            r['size_error']=float(abs(np.median(d)/prior-1)) if d else None
        r['size_status']=raw.get('metric_scale',{}).get('status')
        # image agreement against automatic detections (score >= .5, deduplicated)
        obs=json.loads((a.run/'perceived'/n/'observations.json').read_text());M=np.load(a.run/'perceived'/n/'perception.npz')['masks']
        det=[];[det.append(m) for o,m in sorted(zip(obs,M),key=lambda t:-t[0]['score']) if o['role'] not in IGNORE and o['score']>=.5 and m.sum()<m.size*.3 and all(iou(m,d)<.5 for d in det)]
        sil=[(o,silhouette(o,cam,rgb.shape[:2])) for o in w['objects'] if o.get('mass',0)>0]
        r['detections']=len(det);r['detections_unmatched']=sum(all(iou(d,s)<.25 for _,s in sil) for d in det);r['world_unmatched']=sum(all(iou(s,d)<.25 for d in det) for _,s in sil)
        vis=rgb.copy()
        for d in det:cv2.drawContours(vis,cv2.findContours(d.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],-1,(0,0,255),1)
        for o,s in sil:
            ov=vis.copy();ov[s]=(0,200,0);vis=cv2.addWeighted(vis,.65,ov,.35,0);ys,xs=np.nonzero(s)
            if len(xs):cv2.putText(vis,o['label'][:10],(int(xs.mean())-20,int(ys.min())-3),0,.35,(255,255,255),1)
        r['auto_ok']=bool(r['stable'] and r['push_moves'] and r['interaction'] is not False and (r.get('size_error') is None or r['size_error']<.25))
    else:
        vis=rgb.copy();r['auto_ok']=False
        fail=a.run/'worlds'/n/'FAILED.json';r['failure']=json.loads(fail.read_text()).get('error','')[:120] if fail.exists() else 'no world'
    cv2.putText(vis,f"{key} {'OK' if r['auto_ok'] else 'FAIL'}",(8,22),0,.7,(0,255,255),2);cv2.imwrite(str(out/'overlays'/f'{key}.jpg'),vis);rows.append(r)
ins=[r for r in rows if r['in_scope']]
summ=dict(photos=len(rows),in_scope=len(ins),built_in_scope=sum(r['built'] for r in ins),auto_ok_in_scope=sum(r['auto_ok'] for r in ins),built_all=sum(r['built'] for r in rows),auto_ok_all=sum(r['auto_ok'] for r in rows))
(out/'acceptance.json').write_text(json.dumps(dict(summary=summ,rows=rows),indent=1,ensure_ascii=False))
L=['| 照片 | 範圍 | 建出 | 靜止 | 推得動 | 互動 | 尺寸誤差 | 偵測未對上/世界多出 | 自動判定 |','|---|---|---|---|---|---|---|---|---|']
f=lambda v:'—' if v is None else ('✓' if v else '✗')
for r in rows:L.append(f"| {r['name']} | {'納入' if r['in_scope'] else '排除'} | {f(r['built'])} | {f(r.get('stable'))} | {f(r.get('push_moves'))} | {f(r.get('interaction'))} | {'—' if r.get('size_error') is None else '%.0f%%'%(100*r['size_error'])} | {r.get('detections_unmatched','—')}/{r.get('world_unmatched','—')} | {'通過' if r['auto_ok'] else '未過'} |")
(out/'acceptance.md').write_text('\n'.join(L)+'\n\n'+json.dumps(summ,ensure_ascii=False)+'\n');print('\n'.join(L));print(summ)
