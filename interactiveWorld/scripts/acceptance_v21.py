"""V21 acceptance: adds image agreement and physical plausibility to the V20 checks.

    python3 scripts/acceptance_v21.py --run runtime/closeout_20261223/r10 --scope docs/closeout_scope_v20.json

The V20 automatic check (closeout_acceptance.py, kept unchanged) only asks whether the simulation runs,
moves and touches. It cannot see a 25 cm box drawn over a whole bus. This script projects every
dynamic body back into the photo with its full 3D shape (sphere, box, lathe rings, compound parts) and
compares it with that object's own detection mask, and runs scripts/physics_probe.mjs.

Per object:  iou (visible silhouette vs own mask; bodies nearer the camera hide those behind), recall (share of the mask covered), spill (share of the
             silhouette that lies on no detection mask at all, i.e. on empty background).
Physics:     judged under a gentle push (0.4 x the V20 push speed); the V20 hard push is reported as
             physics_hard and not scored, because a hard flick may legitimately launch a light object.
Per photo:   depth_bad_frac = share of object pairs whose world distances contradict the depth network
                            (clearly ordered in disparity but reversed, or equal disparity but > 1.8x apart)
             geometry_ok  = median and area-weighted iou >= .50, no object with spill > .40, depth_bad_frac <= .25
                            (area weighting and the depth check were added on 2026-12-25 after the cat paw built
                            as a big chess piece and stacked blocks grounded 3 m away passed the median rule)
             missing      = confident object detections (score >= .70, movable role) no body covers
             physics_ok   = no violation from physics_probe.mjs
             base_ok      = V20 stable at rest, push moves the pushed body, standard-size error < 25%
             interaction  = reported, not scored: some body pushed toward its nearest neighbour at x1/x2/x4
                            the V20 speed moves another (scripts/interaction_probe.mjs). Not scored because a
                            correct world of two cars far apart need not interact.
             auto_ok_v21  = base_ok and geometry_ok and physics_ok
Thresholds were fixed on 2026-12-25 before rescoring and are applied to every photo the same way.
Writes <run>/acceptance_v21/{acceptance.json, acceptance.md, overlays/}.
"""
import argparse,json,subprocess,sys
from pathlib import Path
import numpy as np,cv2

ROOT=Path(__file__).resolve().parents[1];VENDOR=ROOT/'vendor/cannon-es.mjs'
sys.path.insert(0,str(ROOT))
IGNORE={'support','board','board_top','board_frame','water','reflection','rail','structure','agent','rope','fixture'}

IOU_MIN,SPILL_MAX,MISS_SCORE,DEPTH_BAD_MAX=.50,.40,.70,.25

def project(P,cam):
    P=np.atleast_2d(P)-np.array(cam['position']);B=np.array([cam['right'],cam['down'],cam['forward']]);q=P@B.T
    return q[:,:2]/np.maximum(q[:,2:],1e-6)*cam['focal_px']+np.array(cam['image_size'])/2,q[:,2]

def quat(q):
    x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

def rot(o):
    if o.get('quaternion'):return quat(o['quaternion'])
    c,s=np.cos(o.get('yaw',0)),np.sin(o.get('yaw',0));return np.array([[c,-s,0],[s,c,0],[0,0,1]])

def box_pts(size):return np.array([[x,y,z] for x in(-1,1) for y in(-1,1) for z in(-1,1)])*np.array(size)/2

def pieces(o):
    """Point sets in the object frame whose convex hulls together cover the body."""
    if o.get('shape')=='sphere':
        u=np.linspace(0,np.pi,9);v=np.linspace(0,2*np.pi,17);r=o['radius']
        return [np.stack([r*np.outer(np.sin(u),np.cos(v)).ravel(),r*np.outer(np.sin(u),np.sin(v)).ravel(),r*np.outer(np.cos(u),np.ones_like(v)).ravel()],1)]
    if o.get('shape')=='lathe' and o.get('profile'):
        prof=o['profile'] if isinstance(o['profile'],list) else json.loads(o['profile'])
        a=np.linspace(0,2*np.pi,17);ring=lambda r,z:np.stack([r*np.cos(a),r*np.sin(a),np.full_like(a,z)],1)
        return [np.vstack([ring(*p),ring(*q)]) for p,q in zip(prof[:-1],prof[1:])]
    if o.get('shape')=='compound' and o.get('parts'):
        out=[]
        for p in o['parts']:
            R=quat(p['quaternion']) if p.get('quaternion') else np.eye(3);out.append(box_pts(p['size'])@R.T+np.array(p['position']))
        return out
    return [box_pts(o['size'])]

def silhouette(o,cam,shape):
    m=np.zeros(shape,'uint8');R=rot(o);p=np.array(o['position'],float)
    for P in pieces(o):
        uv,z=project(P@R.T+p,cam)
        if (z>1e-3).all():cv2.fillConvexPoly(m,cv2.convexHull(np.rint(uv).astype('int32')),1)
    return m.astype(bool)

def summ_missing(l):
    from collections import Counter
    return ', '.join(f'{k}×{v}' if v>1 else k for k,v in Counter(l).items()) or '—'

def iou(a,b):return np.count_nonzero(a&b)/max(np.count_nonzero(a|b),1)

def load_mask(dirs,rel,shape):
    if not rel:return None
    for d in dirs:
        f=d/rel
        if f.exists():
            m=cv2.imread(str(f),0)
            if m is not None:return cv2.resize(m,(shape[1],shape[0]),interpolation=cv2.INTER_NEAREST)>0
    return None

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--scope',type=Path,required=True);p.add_argument('--out_name',default='acceptance_v21');a=p.parse_args()
    scope=json.loads(a.scope.read_text());out=a.run/a.out_name;(out/'overlays').mkdir(parents=True,exist_ok=True);rows=[]
    v20=a.run/'acceptance/acceptance.json';old={r['name']:r for r in json.loads(v20.read_text())['rows']} if v20.exists() else {}
    for n in sorted(d.name for d in (a.run/'perceived').iterdir() if d.is_dir()):
        key=n.lstrip('_');r=dict(name=key,in_scope=key not in scope['excluded']);final=a.run/'worlds'/f'{n}_v19'/'world.json';r['built']=final.exists()
        rgb=cv2.imread(str(a.run/'perceived'/n/'assets/original.jpg'));H,W=rgb.shape[:2];vis=rgb.copy()
        if r['built']:
            w=json.loads(final.read_text());cam=w['camera'];o20=old.get(key,{})
            r['v20_ok']=bool(o20.get('auto_ok'))
            def probe(scale):
                res=subprocess.run(['node',ROOT/'scripts/physics_probe.mjs',final,VENDOR,str(scale)],capture_output=True,text=True)
                try:return json.loads(res.stdout.strip().splitlines()[-1])
                except Exception:return dict(physics_ok=False,violations=['probe error: '+res.stderr[-200:]])
            keys=('action','push_speed','settle_dz_rel','energy_gain_rel','speed_ratio','launch_rel','penetration_rel','rest_penetration_rel','acausal','rest_speed','violations')
            ph,hard=probe(.4),probe(1)
            r['physics']={k:ph.get(k) for k in keys};r['physics_hard']={k:hard.get(k) for k in keys};r['physics_ok']=bool(ph.get('physics_ok'))
            ir=subprocess.run(['node',ROOT/'scripts/interaction_probe.mjs',final,VENDOR],capture_output=True,text=True)
            try:it=json.loads(ir.stdout.strip().splitlines()[-1])
            except Exception:it=dict(reachable=None,error=ir.stderr[-200:])
            r['interaction']=it.get('reachable');r['interaction_how']=it.get('how');r['nearest_gap_rel']=it.get('nearest_gap_rel')
            r['base_ok']=bool(o20.get('stable') and o20.get('push_moves') and (o20.get('size_error') is None or o20['size_error']<.25))
            obs=json.loads((a.run/'perceived'/n/'observations.json').read_text());M=np.load(a.run/'perceived'/n/'perception.npz')['masks']
            M=np.array([cv2.resize(m.astype('uint8'),(W,H),interpolation=cv2.INTER_NEAREST)>0 for m in M]) if M.shape[1:]!=(H,W) else M.astype(bool)
            anymask=np.zeros((H,W),bool)
            for o,m in zip(obs,M):
                if o['score']>=.3 and m.sum()<m.size*.5:anymask|=m
            dirs=[a.run/'worlds'/f'{n}_v19',a.run/'worlds'/n];objs=[]
            # visible silhouettes: render bodies far to near; a body hides what lies behind it
            dynobjs=[o for o in w['objects'] if o.get('mass',0)>0];eye=np.array(cam['position']);fwd=np.array(cam['forward'])
            full={o['id']:silhouette(o,cam,(H,W)) for o in dynobjs};order=sorted(dynobjs,key=lambda o:(np.array(o['position'])-eye)@fwd)
            visible={};nearer=np.zeros((H,W),bool)
            for o in order:visible[o['id']]=full[o['id']]&~nearer;nearer|=full[o['id']]
            for o in dynobjs:
                s=visible[o['id']];m=load_mask(dirs,o.get('source_mask'),(H,W))
                e=dict(id=o['id'],label=o['label'],shape=o.get('shape'),area=int(s.sum()))
                if m is not None and m.any():e.update(iou=round(iou(s,m),3),recall=round(np.count_nonzero(s&m)/max(m.sum(),1),3))
                e['spill']=float(round(np.count_nonzero(s&~anymask)/max(s.sum(),1),3));objs.append((o,s,m,e))
            # depth consistency with the depth network (affine-invariant disparity: larger = nearer). The
            # original view cannot tell a small near box from a big far one; the depth map can.
            disp=np.load(a.run/'perceived'/n/'perception.npz')['depth'];disp=cv2.resize(disp.astype('float32'),(W,H)) if disp.shape!=(H,W) else disp
            dd=[(float(np.median(disp[m])),float((np.array(o['position'])-eye)@fwd)) for o,s_,m,e in objs if m is not None and m.any()]
            bad=tot=0
            for i in range(len(dd)):
                for j in range(i+1,len(dd)):
                    (di,zi),(dj,zj)=dd[i],dd[j];rel=abs(di-dj)/max(di,dj,1e-6);ratio=max(zi,zj)/max(min(zi,zj),1e-6)
                    if rel>.15:tot+=1;bad+=int((di-dj)*(zi-zj)>0)        # clearly ordered in the depth map: nearer must be nearer
                    elif rel<.10:tot+=1;bad+=int(ratio>1.8)             # same depth in the depth map: world distance within 1.8x
            r['depth_pairs']=tot;r['depth_bad_frac']=round(bad/tot,3) if tot else None
            r['objects']=[e for *_,e in objs];ious=[e['iou'] for e in r['objects'] if 'iou' in e]
            r['iou_median']=float(np.median(ious)) if ious else None;r['iou_min']=float(min(ious)) if ious else None;r['spill_max']=float(max((e['spill'] for e in r['objects']),default=0))
            det=[]
            for o,m in sorted(zip(obs,M),key=lambda t:-t[0]['score']):
                if o['role'] in IGNORE or o['score']<MISS_SCORE or m.sum()>=m.size*.3 or m.sum()<64:continue
                if all(iou(m,d)<.5 for _,d in det):det.append((o,m))
            covered=lambda m:any(np.count_nonzero(s&m)/max(m.sum(),1)>=.3 for _,s,_,_ in objs)
            r['missing']=[o['label'] for o,m in det if not covered(m)]
            aw=[(e['iou'],e['area']) for e in r['objects'] if 'iou' in e];r['iou_area_weighted']=float(sum(i*a_ for i,a_ in aw)/max(sum(a_ for _,a_ in aw),1)) if aw else None
            r['depth_ok']=r['depth_bad_frac'] is None or r['depth_bad_frac']<=DEPTH_BAD_MAX
            r['geometry_ok']=bool(bool(ious) and r['iou_median']>=IOU_MIN and r['iou_area_weighted']>=IOU_MIN and r['spill_max']<=SPILL_MAX and r['depth_ok'])
            r['auto_ok_v21']=bool(r['base_ok'] and r['geometry_ok'] and r['physics_ok'])
            for o,m in det:
                if not covered(m):cv2.drawContours(vis,cv2.findContours(m.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],-1,(255,0,255),2)
            for o,s,m,e in objs:
                bad=e.get('iou',1)<IOU_MIN or e['spill']>SPILL_MAX;ov=vis.copy();ov[s]=(0,0,230) if bad else (0,200,0);vis=cv2.addWeighted(vis,.62,ov,.38,0)
                if m is not None:cv2.drawContours(vis,cv2.findContours(m.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],-1,(255,255,0),1)
        else:r.update(v20_ok=False,base_ok=False,geometry_ok=False,physics_ok=False,auto_ok_v21=False)
        tag=f"{key} {'OK' if r['auto_ok_v21'] else 'FAIL'}"+('' if not r['built'] else f" iou {r['iou_median'] if r['iou_median'] is not None else '-'} spill {r['spill_max']:.2f}")
        cv2.putText(vis,tag,(8,24),0,.7,(0,255,255),2);cv2.imwrite(str(out/'overlays'/f'{key}.jpg'),vis);rows.append(r)
    ins=[r for r in rows if r['in_scope']];cnt=lambda k:sum(bool(r.get(k)) for r in ins)
    summ=dict(in_scope=len(ins),built=cnt('built'),v20_ok=cnt('v20_ok'),base_ok=cnt('base_ok'),interaction_reachable=cnt('interaction'),interaction_possible=sum(r.get('interaction') is not None for r in ins),geometry_ok=cnt('geometry_ok'),depth_ok=sum(bool(r.get('depth_ok')) and r['built'] for r in ins),physics_ok=cnt('physics_ok'),auto_ok_v21=cnt('auto_ok_v21'),
              iou_median_all=float(np.median([e['iou'] for r in ins for e in r.get('objects',[]) if 'iou' in e] or [0])))
    (out/'acceptance.json').write_text(json.dumps(dict(thresholds=dict(iou_min=IOU_MIN,spill_max=SPILL_MAX,missing_score=MISS_SCORE,depth_bad_max=DEPTH_BAD_MAX),summary=summ,rows=rows),indent=1,ensure_ascii=False))
    f=lambda v:'—' if v is None else ('✓' if v else '✗')
    L=['| 照片 | 範圍 | V20 | 基本 | 可互動 | IoU 中位 | 最差 IoU | 最大外溢 | 深度矛盾 | 漏建 | 幾何 | 物理 | 物理問題（輕推） | 重推時 | V21 |','|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        ph=r.get('physics') or {}
        L.append(f"| {r['name']} | {'納入' if r['in_scope'] else '排除'} | {f(r.get('v20_ok'))} | {f(r.get('base_ok'))} | {f(r.get('interaction'))} | {r.get('iou_median') if r.get('iou_median') is not None else '—'} | {r.get('iou_min') if r.get('iou_min') is not None else '—'} | {r.get('spill_max','—')} | {r.get('depth_bad_frac') if r.get('depth_bad_frac') is not None else '—'} | {summ_missing(r.get('missing',[]))} | {f(r.get('geometry_ok'))} | {f(r.get('physics_ok'))} | {', '.join(ph.get('violations') or []) or '—'} | {', '.join((r.get('physics_hard') or {}).get('violations') or []) or '—'} | {f(r['auto_ok_v21'])} |")
    (out/'acceptance.md').write_text('\n'.join(L)+'\n\n'+json.dumps(summ,ensure_ascii=False)+'\n');print('\n'.join(L));print(summ)

if __name__=='__main__':main()
