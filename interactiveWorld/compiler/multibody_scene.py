"""Role-aware scene compiler for fixed concept detections; no filename branches.

Inductive priors: upright rotational pieces, rectangular boards, coplanar
pendulum interaction, primitive scale/thickness. This is not arbitrary 3D truth.
"""
import json,copy
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from .automatic_scene import compile_world,deduplicate_instances,CONFIG
from .instance_relations import resolve_instance_relations
from .structured_dominos import project,rays,ground


def quad_mask(mask):
 c,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 if not c:raise ValueError('Empty support mask')
 hull=cv2.convexHull(np.concatenate(c));per=cv2.arcLength(hull,True)
 for e in np.linspace(.005,.12,80):
  q=cv2.approxPolyDP(hull,e*per,True)
  if len(q)==4:
   q=q[:,0].astype('float32');center=q.mean(0);q=q[np.argsort(np.arctan2(q[:,1]-center[1],q[:,0]-center[0]))];return np.roll(q,-np.argmin(q.sum(1)),axis=0)
 raise ValueError('No quadrilateral support')


def board_camera(mask,image_size):
 W,H=image_size;q=quad_mask(mask);L=.50;corners=np.array([[-L/2,L/2,0],[L/2,L/2,0],[L/2,-L/2,0],[-L/2,-L/2,0]],float);f=1.2*max(W,H);K=np.array([[f,0,W/2],[0,f,H/2],[0,0,1]],float)
 ok,r,t=cv2.solvePnP(corners,q.astype(float),K,None,flags=cv2.SOLVEPNP_ITERATIVE)
 if not ok:raise ValueError('Board calibration failed')
 R=cv2.Rodrigues(r)[0];eye=(-R.T@t).ravel()
 if eye[2]<=0:raise ValueError('Invalid above-board camera')
 return dict(position=eye.tolist(),right=R[0].tolist(),down=R[1].tolist(),forward=R[2].tolist(),image_size=[W,H],focal_px=f,target=[0,0,0],estimation='Automatically segmented square-board PnP; .5m nominal board-size prior'),q


def color_of(rgb,mask):
 pixels=rgb[mask];value=pixels.max(1);p=pixels[(value>=np.percentile(value,35))&(value<=np.percentile(value,80))];return np.median(p if len(p) else pixels,axis=0).astype(int).tolist()


def foot(o):
 y,x=np.nonzero(o['mask']);low=y>=np.percentile(y,97);return np.array([np.median(x[low]),np.percentile(y,98)])


def upright_geometry(o,camera,z0=0):
 y,x=np.nonzero(o['mask']);bottom=foot(o);base=ground([bottom],camera,z0)[0];top=float(np.percentile(y,2));u=float(np.median(x[y<=np.percentile(y,5)]));ray=rays([[u,top]],camera)[0];eye=np.array(camera['position']);t=((base[:2]-eye[:2])@ray[:2])/max(ray[:2]@ray[:2],1e-9);height=float(np.clip((eye+t*ray)[2]-z0,.015,.45));depth=(base-eye)@np.array(camera['forward']);width=float(np.clip((np.percentile(x,98)-np.percentile(x,2))*depth/camera['focal_px'],.008,.20));return base,height,width


def footprint_geometry(o,camera,z0,H):
 """V20: oriented ground footprint from the visible bottom edge (lowest mask pixel per column projected
 onto the support plane). The hidden depth is a prior: at least 0.6 x min(length, height), with the
 centre moved away from the camera by the unseen part. Returns centre xy, length, width, yaw or None."""
 y,x=np.nonzero(o['mask'])
 if len(x)<35:return None
 cols=np.unique(x);bottom=np.array([[c,y[x==c].max()] for c in cols[::max(1,len(cols)//80)]],float)
 try:P=ground(bottom,camera,z0)[:,:2]
 except ValueError:return None
 (cx,cy),(a,b),ang=cv2.minAreaRect(P.astype('float32'));L,S0=(a,b) if a>=b else (b,a);theta=np.deg2rad(ang if a>=b else ang+90)
 if L<=1e-4:return None
 S=float(min(L,max(S0,.6*min(L,H))));axis=np.array([np.cos(theta),np.sin(theta)]);normal=np.array([-axis[1],axis[0]]);eye=np.array(camera['position'][:2])
 if normal@(np.array([cx,cy])-eye)<0:normal=-normal
 centre=np.array([cx,cy])+normal*(S-S0)/2
 return centre,float(L),S,float(theta)


def stacked_geometry(o,camera,below,z0):
 """V20: a stacked object sits at the depth of the object below it (vertical plane facing the camera
 through its centre), so the result does not depend on a floor-plane ray that may miss near the horizon."""
 y,x=np.nonzero(o['mask']);eye=np.array(camera['position']);n=np.array(camera['forward'],float);n[2]=0;n/=max(np.linalg.norm(n),1e-9);c=np.array(below['position'])
 def hit(uv):r=rays([uv],camera)[0];t=((c-eye)@n)/max(r@n,1e-9);return eye+t*r
 base=hit(foot(o));top=hit([float(np.median(x[y<=np.percentile(y,5)])),float(np.percentile(y,2))])
 depth=(base-eye)@np.array(camera['forward']);H=float(np.clip(top[2]-base[2],.015,.45));W=float(np.clip((np.percentile(x,98)-np.percentile(x,2))*depth/camera['focal_px'],.008,.20))
 base[2]=z0;return base,H,W


def profile_from_mask(o,H,W):
 y,x=np.nonzero(o['mask']);top,bottom=np.percentile(y,[1,99]);samples=[]
 for v in np.linspace(bottom,top,12):
  xx=x[abs(y-v)<max(2,(bottom-top)/35)]
  width=np.percentile(xx,95)-np.percentile(xx,5) if len(xx)>4 else (o['box'][2]-o['box'][0])*.35
  samples.append([float(max(.001,W/2*width/max(o['box'][2]-o['box'][0],1))),float((bottom-v)/max(bottom-top,1)*H)])
 samples[0][0]=max(samples[0][0],max(p[0] for p in samples[:3])*.85)
 return samples


def lathe_collision(profile,sides=8):
 parts=[]
 for (r0,z0),(r1,z1) in zip(profile,profile[1:]):
  if z1-z0<1e-5:continue
  a=np.arange(sides)*2*np.pi/sides;vertices=np.r_[np.c_[np.cos(a)*r0,np.sin(a)*r0,np.full(sides,z0)],np.c_[np.cos(a)*r1,np.sin(a)*r1,np.full(sides,z1)]]
  faces=[list(range(sides-1,-1,-1)),list(range(sides,sides*2))]+[[i,(i+1)%sides,(i+1)%sides+sides,i+sides] for i in range(sides)]
  parts.append(dict(vertices=vertices.tolist(),faces=faces))
 return parts


def truncated_circle(mask,c0,r0,margin=2):
 """V21: when a ball's mask touches the image border the enclosing circle of the visible part is too
 small and shifted inward. Fit a circle (algebraic least squares) to the contour points that are not on
 the border; keep the enclosing circle when the mask is not truncated or the fit is ill-posed."""
 h,w=mask.shape;cs,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
 if not cs:return c0,r0
 P=max(cs,key=cv2.contourArea)[:,0,:].astype(float);edge=(P[:,0]<=margin)|(P[:,1]<=margin)|(P[:,0]>=w-1-margin)|(P[:,1]>=h-1-margin)
 if edge.mean()<.05 or (~edge).sum()<12:return c0,r0
 Q=P[~edge];A=np.c_[2*Q,np.ones(len(Q))];b=(Q**2).sum(1);(cx,cy,k),*_=np.linalg.lstsq(A,b,rcond=None);r=float(np.sqrt(max(k+cx*cx+cy*cy,0)))
 if not (r0<=r<=3*r0):return c0,r0
 return (float(cx),float(cy)),r


def reject_depth_contradictions(world,root,depth,min_pairs=3):
 """V21: every free body is placed by assuming it rests on the support. A body that does not (a paw
 above a board, a screen standing far back, an object held up) gets a world distance that contradicts
 the depth network against most other bodies. Pairs: clearly ordered in disparity (> 15%) must keep the
 order; equal disparity (< 10%) must lie within 1.8x in distance. A body contradicting more than half of
 >= min_pairs pairs is removed, worst first, while at least two bodies remain. Disparity is affine
 invariant, so only order and ratios are used."""
 cam=world['camera'];eye=np.array(cam['position']);fwd=np.array(cam['forward']);h,w=depth.shape
 joint={j.get('object') for j in world.get('joints',[])}|{j.get('target') for j in world.get('joints',[])}
 carriers={o.get('stacked_on') for o in world['objects'] if o.get('stacked_on')}
 cand=[]
 for o in world['objects']:
  if o.get('mass',0)<=0 or not o.get('source_mask') or o['id'] in joint:continue
  m=np.array(Image.open(root/o['source_mask']))>0
  if m.shape!=depth.shape:m=cv2.resize(m.astype('uint8'),(w,h),interpolation=cv2.INTER_NEAREST)>0
  if m.any():cand.append([o,float(np.median(depth[m])),float((np.array(o['position'])-eye)@fwd)])
 removed=[]
 while len(cand)>2:
  worst=None
  for i,(o,di,zi) in enumerate(cand):
   bad=tot=0
   for j,(p,dj,zj) in enumerate(cand):
    if i==j:continue
    rel=abs(di-dj)/max(di,dj,1e-6);ratio=max(zi,zj)/max(min(zi,zj),1e-6)
    if rel>.15:tot+=1;bad+=int((di-dj)*(zi-zj)>0)
    elif rel<.10:tot+=1;bad+=int(ratio>1.8)
   if tot>=min_pairs and bad/tot>.5 and o['id'] not in carriers and (worst is None or bad/tot>worst[1]):worst=(i,bad/tot)
  if worst is None:break
  o=cand.pop(worst[0])[0];removed.append(dict(label=o['label'],id=o['id'],reason=f'world distance contradicts depth network for {worst[1]:.0%} of object pairs; not resting on the support'))
 if removed:
  ids={r['id'] for r in removed};world['objects']=[o for o in world['objects'] if o['id'] not in ids];world.setdefault('rejected',[]).extend(removed)
 return world


def compile_multibody(rgb,depth,raw,root):
 root=Path(root)
 if root.exists():raise ValueError('Fresh output required')
 detections_all=[(o['role'],o['mask']) for o in raw if o.get('mask') is not None]  # V21: occluders for silhouette fitting
 if any(o['role']=='water' for o in raw) and any(o['label']=='rubber duck' for o in raw):
  from .floating_scene import compile_floating
  return compile_floating(rgb,depth,raw,root)
 (root/'assets').mkdir(parents=True);Image.fromarray(rgb).save(root/'assets/original.jpg',quality=95);h,w=rgb.shape[:2];rejected=[]
 # V20: COCO coverage names only fill in when the domain bank sees nothing of that kind.
 from .perception_roles import COVERAGE
 MOVERS=('sphere','rigid','lathe')
 # V20 r3 gate: coverage objects are enabled only when the domain bank has no confident object
 # (best domain score < .85, or clearly below the best coverage score). When enabled, weak
 # domain-bank objects (< .6) are dropped as the likely confusions. Supports are all kept and the
 # working support is chosen by object contacts below.
 cm=[o.get('score',0) for o in raw if o['role'] in MOVERS and o['label'] not in COVERAGE];vm=[o.get('score',0) for o in raw if o['role'] in MOVERS and o['label'] in COVERAGE]
 coverage_on=bool(vm) and (not cm or max(cm)<.85 or max(cm)<max(vm)-.05)
 from .ablation import off as _off, on as _on
 if not _off('coverage_gate'):raw=[o for o in raw if not (o['role'] in MOVERS and ((o['label'] in COVERAGE and not coverage_on) or (o['label'] not in COVERAGE and coverage_on and o.get('score',0)<.6)))]
 # Select structured fitting by repeated-object evidence, never input filename.
 dominoes=[o for o in raw if o['label']=='domino'];structured_fallback=None
 if len(dominoes)>=6 and not any(o['role']=='board' and o['label']=='chessboard' for o in raw):
  from .structured_dominos import build_structured
  from .mass_properties import annotate_mass_properties
  import hashlib
  eligible=[dict(o,kind='structure' if o['role']=='structure' else 'support' if o['role']=='support' else 'sphere' if o['role']=='sphere' else 'box') for o in raw if o['role'] in ['structure','support','sphere'] or o['label'] in ['domino','wooden block']]
  prior=json.loads((Path(__file__).resolve().parents[1]/'configs/domino_shape_prior.json').read_text())
  try:world=build_structured(rgb,eligible,root,prior,None)
  except ValueError as e:world=None;structured_fallback=f'structured domino fit failed ({e}); general multibody route used'  # V20: e.g. stacked blocks, not upright rows
 else:world=None
 if world is not None:
  world['source_pixel_sha256']=hashlib.sha256(rgb.tobytes()).hexdigest()
  world['source_image_sha256']=hashlib.sha256((root/'assets/original.jpg').read_bytes()).hexdigest()
  world['physics']=dict(si_contact_units=True,internal_substep_s=1/1920,ground_friction=.45,ground_restitution=.02,object_friction=.3,object_restitution=.12,separate_ball_contacts=True)
  world['joints']=[];world['floor_z']=0;world['compiler_route']='repeated_rigids_joint_structure';world=annotate_mass_properties(world)
  (root/'world.json').write_text(json.dumps(world,indent=2));return world
 raw=[o for o in raw if o['role']!='structure']
 rails=[o for o in raw if o['role']=='rail'];raw=[o for o in raw if o['role']!='rail']  # V19: static boundaries only
 agents=[o for o in raw if o['role']=='agent'];raw=[o for o in raw if o['role']!='agent']  # V20: hands/cues/clubs are pushers, not objects
 auxiliaries=[o for o in raw if o['role'] in ['board_top','board_frame']]
 raw=[o for o in raw if o['role'] not in ['board_top','board_frame']]
 obs=[]
 for o in raw:
  o=dict(o);o['kind']='support' if o['role'] in ['support','board','water'] else 'sphere' if o['role']=='sphere' else 'box';obs.append(o)
 filtered=[]
 for o in obs:
  from .scene_evidence import spurious_sphere
  reason='Low-confidence flattened generic ball fragment' if spurious_sphere(o) else None;area=o['mask'].sum()
  for parent in obs:
   if parent is o:continue
   inter=(o['mask']&parent['mask']).sum();other=parent['mask'].sum()
   if o['kind']!='support' and parent['kind']=='support' and inter/max(area+other-inter,1)>.7:reason='Duplicate support hypothesis'
   if o['kind']=='sphere' and parent['role']=='lathe' and area<other*.75 and inter/max(area,1)>.85:reason='Spherical head belongs to complete upright piece'
   if o['role']=='rigid' and parent['role']=='fixture' and area<other*.7 and inter/max(area,1)>.85:reason='Base is part of detected complete fixture'
   if o['label']=='wooden block' and o['score']<.6 and parent['role']=='board' and inter/max(area,1)>.9:reason='Low-confidence rigid hypothesis contained in board'
  if reason:rejected.append(dict(label=o['label'],box=o['box'],reason=reason))
  else:filtered.append(o)
 obs,duplicates=deduplicate_instances(filtered,.6);rejected+=duplicates
 obs,parts_rejected=resolve_instance_relations(obs);rejected+=parts_rejected
 boards=[o for o in obs if o['role']=='board'];supports=[o for o in obs if o['role']=='support'];fixtures=[o for o in obs if o['role']=='fixture'];water=any(o['role']=='water' for o in obs)
 if boards:
  from .instance_relations import merge_tiny_upright_fragments
  obs,fragment_merges=merge_tiny_upright_fragments(rgb,obs);rejected+=fragment_merges
 # V20 r2: the working support is the one most object feet stand on (domain names win ties, then area)
 def _contacts(sup):
  dist=cv2.distanceTransform((~sup['mask'].astype(bool)).astype('uint8'),cv2.DIST_L2,3);c=0  # same foot tolerance as the support test
  for o in obs:
   if o['role'] in ('sphere','rigid','lathe') and o['mask'].sum()>=35:  # same minimum mask as compile_world
    u,v=np.rint(foot(o)).astype(int);c+=int(dist[min(max(v,0),h-1),min(max(u,0),w-1)]<=max(12,h*.05))
  return c
 def _pick(sups):
  core_s=[o for o in sups if o['label'] not in COVERAGE]
  if core_s and max(_contacts(o) for o in core_s)>0:return max(core_s,key=lambda o:(_contacts(o),o['mask'].sum()))  # domain support carrying objects
  return max(sups,key=lambda o:(_contacts(o),o['label'] not in COVERAGE,o['mask'].sum()))  # e.g. cars on a road beside grass
 main=max(boards,key=lambda o:o['score']) if boards else _pick(supports) if supports else None
 if water and any(o['label']=='rubber duck' for o in obs):raise ValueError('Unsupported fluid scene: water/reflection requires buoyancy, not a rigid ground-plane substitution')
 if main is None and any(o['label']=='rubber duck' for o in obs):raise ValueError('Water/reflection scene has no supported water geometry; refuse ground-plane duck substitution')
 if not _off('support_from_contacts') and main is not None and main['role']=='support' and _contacts(main)==0 and any(o['role'] in ('sphere','rigid','lathe') for o in obs):
  rejected.append(dict(label=main['label'],reason='detected supports carry no object foot; support inferred from object contacts'));main=None  # V20, e.g. cup on an unnamed tray, bus on an undetected road
 if main is None:  # V20: no support concept seen (seamless backdrop) or none carries an object -> infer the support from object contacts
  movers=[o for o in obs if o['role'] in ('sphere','rigid','lathe')]
  if not movers:raise ValueError('No reliable support surface')
  feet=np.array([foot(o)[1] for o in movers]);line=float(np.median(feet));band=np.zeros((h,w),bool);band[int(max(0,line-.02*h)):,:]=True
  for o in movers:band&=~o['mask']
  main=dict(label='inferred support',role='support',kind='support',score=0.,mask=band,box=[0,int(line),w,h],inferred_from='median object foot row');supports=[main];obs.append(main)
 plane_support=main if main['role']=='support' else _pick(supports) if supports and 'chessboard' not in main['label'] else main
 from .scene_evidence import support_completion
 support_union=support_completion(plane_support['mask'],plane_support['label'])
 if 'chessboard' not in main['label']:
  for board in boards:support_union|=board['mask']
 board_fit=None;board_quad=None;board_camera_estimate=None
 if boards and 'chessboard' in main['label']:
  from .board_geometry import fit_square_support
  tops=[o for o in auxiliaries if o['role']=='board_top'];surface_mask=max(tops,key=lambda o:o['score'])['mask'] if tops else main['mask']
  candidates=[o for o in obs if o['label'] in ['chess piece','toy car']] or [o for o in obs if o['role'] in ['lathe','rigid']];heights=[o['box'][3]-o['box'][1] for o in candidates];minimum=float(np.nonzero(surface_mask)[0].min())-np.median(heights)*1.2
  feet=[foot(o) for o in candidates if o['box'][3]>=minimum]
  board_camera_estimate,board_quad,board_fit=fit_square_support(surface_mask,[w,h],feet)
  support_union=np.zeros((h,w),'uint8');cv2.fillConvexPoly(support_union,np.rint(board_quad).astype('int32'),1);support_union=support_union.astype(bool)
 distance=cv2.distanceTransform((~support_union).astype('uint8'),cv2.DIST_L2,3)
 physical=[];suspended=[];unsupported=[];STACK_DEPTH=.065  # V21: stacked blocks differ by <= .048, occluded pieces by >= .084 (r18 measurements)
 lathe_generic=not boards and not any(o['role'] in ('sphere','rigid') for o in obs)  # V20: only rotational objects seen -> generic upright lathe bodies
 # V21: a repeated set of similar upright rotational objects (>= 3, heights within 1.6x of their median),
 # e.g. bowling pins, is also generic even beside a ball; single board-less 'pieces' stay rejected
 _lh=[o['box'][3]-o['box'][1] for o in obs if o['role']=='lathe']
 lathe_set=not boards and len(_lh)>=3 and sum(.625<=x/np.median(_lh)<=1.6 for x in _lh)>=3
 if _off('lathe_generic'):lathe_generic=lathe_set=False
 _dmed=lambda o:float(np.median(depth[o['mask'].astype(bool)]))
 for o in obs:
  if o['role'] in ['support','board','fixture','rope','water','reflection']:continue
  if o['role']=='lathe' and not boards and not lathe_generic and not (lathe_set and .625<=(o['box'][3]-o['box'][1])/np.median(_lh)<=1.6):
   rejected.append(dict(label=o['label'],box=o['box'],reason='Chess-piece hypothesis lacks a detected board context in this bounded-domain compiler'));continue
  u,v=np.rint(foot(o)).astype(int);u=np.clip(u,0,w-1);v=np.clip(v,0,h-1)
  if o['role']=='sphere' and fixtures:suspended.append(o);continue
  unsupported.append(o)
 # V20 support decision, lowest foot first: an object whose foot lands on the upper part of an
 # already accepted non-sphere object rests on it (stack); otherwise it must stand on the support.
 for o in sorted(unsupported,key=lambda o:-foot(o)[1]):
  u,v=np.clip(np.rint(foot(o)).astype(int),0,[w-1,h-1]);lower=None
  for c in ([] if _off('stacking') else physical):
   if o['role']!='rigid' or c['role']!='rigid' or foot(c)[1]<=v+2:continue  # boxes on boxes only; pieces/balls are occluded, not stacked
   dz=abs(_dmed(o)-_dmed(c))/max(_dmed(o),_dmed(c),1e-6)
   if dz>STACK_DEPTH:continue  # an occluded object behind is farther; a stacked one sits at the same depth
   top_c,bot_c=c['box'][1],c['box'][3];m=c['mask'][max(0,v-4):min(h,v+8),max(0,u-4):min(w,u+5)]
   if m.any() and v<=top_c+.4*(bot_c-top_c) and (lower is None or foot(c)[1]<foot(lower)[1]):lower=c
  if lower is not None:o['stack_on']=lower;physical.append(o);continue
  if distance[v,u]>max(12,h*.05):rejected.append(dict(label=o['label'],box=o['box'],reason='Foot outside automatically selected support'));continue
  physical.append(o)
 # V21: a far speck beside a main object (short side < 2% of the image width and < 1/8 of the largest
 # object's short side) cannot be sized from a few pixels; it is dropped rather than built degenerate
 if physical and not _off('tiny_secondary'):
  _ss=lambda o:min(o['box'][2]-o['box'][0],o['box'][3]-o['box'][1]);_big=max(_ss(o) for o in physical)
  _tiny=[o for o in physical if _ss(o)<.02*w and _ss(o)<_big/8 and not any(c.get('stack_on') is o for c in physical)]
  for o in _tiny:rejected.append(dict(label=o['label'],box=o['box'],reason='far speck beside a much larger object; too few pixels to size'))
  physical=[o for o in physical if all(o is not t for t in _tiny)]
 if not physical:raise ValueError('No supported objects')
 cfg=dict(CONFIG,contact_depth_filter=False,max_support_gap_fraction=.2,allow_nonconvex_single_instances=True,retain_surfaces=False)
 boot=compile_world(rgb,depth,[o for o in physical if o.get('stack_on') is None]+[dict(plane_support,kind='support')],root,cfg);camera=boot['camera'];camera_note='Relative-depth support fit'
 if 'chessboard' in main['label']:
  camera=board_camera_estimate;camera_note='Occlusion-aware square board calibration; inferred hidden corner'
 metric_record=dict(status='board calibration route; standard-size rule not used')
 if 'chessboard' not in main['label'] and not _off('metric_scale'):  # V20: replace the nominal 9 cm prior when a standard-size object is seen
  from .metric_scale import known_size_scale,scaled_camera
  scale,metric_record=known_size_scale(raw,[o for o in physical if o.get('stack_on') is None],camera)
  if scale!=1.:camera=scaled_camera(camera,scale);camera_note+='; metric scale from standard-size objects'
 objects=[];surfaces=[];floor_z=0;board_top=0;raised_support_mask=None
 if boards:
  q=np.array(board_quad,dtype='float32') if board_quad is not None else quad_mask(main['mask']);thickness=.012 if 'cutting' in main['label'] else .02;board_top=thickness if 'cutting' in main['label'] else 0;floor_z=0 if board_top else -thickness;points=ground(q,camera,board_top);pixels=rgb[main['mask']];color=np.median(pixels,axis=0).astype(int).tolist();outtex=np.zeros((512,512,3),'uint8')
  if 'chessboard' in main['label']:
   visible=surface_mask.copy()
   for o in physical:visible&=~cv2.dilate(o['mask'].astype('uint8'),np.ones((5,5),'uint8')).astype(bool)
   p=rgb[visible];p=p if len(p)>50 else pixels;val=p.mean(1);dark=np.median(p[val<np.percentile(val,35)],axis=0);light=np.median(p[val>np.percentile(val,65)],axis=0);yy,xx=np.indices((512,512));outtex[:]=dark;outtex[((xx//64+yy//64)%2)==1]=light
  else:
   mask=np.zeros((h,w),'uint8')
   for o in physical:mask|=o['mask'].astype('uint8')
   clean=cv2.inpaint(rgb,cv2.dilate(mask,np.ones((9,9),'uint8')),8,cv2.INPAINT_TELEA);M=cv2.getPerspectiveTransform(q,np.float32([[0,0],[511,0],[511,511],[0,511]]));outtex=cv2.warpPerspective(clean,M,(512,512))
  raised_support_mask=np.zeros((h,w),'uint8');cv2.fillConvexPoly(raised_support_mask,np.rint(q).astype('int32'),1)
  Image.fromarray(outtex).save(root/'assets/board.png');surfaces=[dict(id='support_board',boundary_world=points.tolist(),thickness=thickness,top_z=board_top,texture='assets/board.png',side_color_rgb=color,frame_inset_fraction=.03,source_corners_px=q.tolist())]
 built={}
 for o in physical:
  identifier=f'object_{len(objects):02}';color=color_of(rgb,o['mask']);mask_path=f'assets/{identifier}_mask.png';Image.fromarray(o['mask'].astype('uint8')*255).save(root/mask_path);u,v=foot(o);z0=0
  if boards and board_top:
   z0=board_top if raised_support_mask[min(h-1,int(v)),min(w-1,int(u))] else 0
  if o.get('stack_on') is not None:
   below=built.get(id(o['stack_on']))
   if below is None or below['shape']=='sphere':rejected.append(dict(label=o['label'],box=o['box'],reason='Stack support not built'));continue
   z0=float(below['position'][2]+below['size'][2]/2)
  if o['kind']=='sphere':
   cs,_=cv2.findContours(o['mask'].astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);(u,v),rp=cv2.minEnclosingCircle(max(cs,key=cv2.contourArea))
   if not _off('truncated_sphere'):(u,v),rp=truncated_circle(o['mask'],(u,v),rp)  # V21: ball cut by the image border
   ray=rays([[u,v]],camera)[0];eye=np.array(camera['position']);k=rp/camera['focal_px'];t=(eye[2]-z0)/(k-ray[2]);R=float(k*t)
   if t<=0 or R<=0:rejected.append(dict(label=o['label'],reason='Invalid sphere support intersection'));continue
   p=eye+ray*t;obj=dict(shape='sphere',radius=R,size=[R*2]*3,position=p.tolist(),mass=float(900*4/3*np.pi*R**3),yaw=0)
  else:
   if o.get('stack_on') is not None:base,H,W=stacked_geometry(o,camera,below,z0)
   else:base,H,W=upright_geometry(o,camera,z0)
   p=base.copy();p[2]+=H/2;eye=np.array(camera['position']);normal=eye[:2]-base[:2];yaw=float(np.arctan2(normal[1],normal[0])-np.pi/2)
   size=[W,W*(.38 if H/W>1.7 else .7),H]
   fp=footprint_geometry(o,camera,z0,H) if _on('footprint') and o['role']=='rigid' and o.get('stack_on') is None and H/W<=1.7 else None  # V20: low/long boxes (cars, books lying, blocks)
   if fp is not None and fp[1]<=W*1.6:p[:2]=fp[0];size=[fp[1],fp[2],H];yaw=fp[3]
   obj=dict(shape='box',position=p.tolist(),size=size,yaw=yaw,mass=float(max(.01,550*size[0]*size[1]*H*.4/.7)),footprint='visible bottom edge' if fp is not None and fp[1]<=W*1.6 else 'silhouette width prior')
   if o['role']=='lathe':
    profile=profile_from_mask(o,H,W);profile=[[r,z-H/2] for r,z in profile];volumes=np.array([np.pi*(b[1]-a[1])*(a[0]**2+a[0]*b[0]+b[0]**2)/3 for a,b in zip(profile,profile[1:])]);centroids=np.array([a[1]+(b[1]-a[1])*(a[0]**2+2*a[0]*b[0]+3*b[0]**2)/(4*(a[0]**2+a[0]*b[0]+b[0]**2)) for a,b in zip(profile,profile[1:])]);volume=volumes.sum();obj['center_of_mass_local']=[0,0,float(np.average(centroids,weights=volumes))];obj.update(shape='lathe',size=[W,W,H],mass=float(max(.008,550*volume)),profile=profile,collision_parts=lathe_collision(profile),yaw=0,appearance='Observed silhouette revolved; hidden rotational-symmetry prior, knight geometry approximate')
  obj.update(id=identifier,label=o['label'],color_rgb=color,source_mask=mask_path,source_box_px=o['box'],role=o['role'])
  if o.get('stack_on') is not None:obj['stacked_on']=built[id(o['stack_on'])]['id']
  objects.append(obj);built[id(o)]=obj
 if not objects:raise ValueError('Object geometry failed')
 joints=[]
 if suspended:
  targets=[o for o in objects if o['shape']!='sphere' and o.get('mass',0)>0]
  if not targets:raise ValueError('No grounded target for hanging object plane')
  for bob_obs in suspended:
   target=min(targets,key=lambda o:abs(np.mean(o['source_box_px'][::2])-np.mean(bob_obs['box'][::2])));cs,_=cv2.findContours(bob_obs['mask'].astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);(u,v),rp=cv2.minEnclosingCircle(max(cs,key=cv2.contourArea));eye=np.array(camera['position']);normal=np.array(camera['forward']);normal[2]=0;normal/=np.linalg.norm(normal);ray=rays([[u,v]],camera)[0];t=((np.array(target['position'])-eye)@normal)/(ray@normal);p=eye+ray*t;R=rp/camera['focal_px']*t
   if p[2]<R:raise ValueError('Hanging bob inferred below ground')
   # Find the hanging line in an automatic strip above the detected bob.
   gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY);edges=cv2.Canny(gray,45,110);top=int(bob_obs['box'][1]);x1=max(0,int(u-rp*.45));x2=min(w,int(u+rp*.45));line=edges[:max(top-5,1),x1:x2];columns=line.sum(0);anchor_u=float(x1+np.argmax(columns));ys=np.flatnonzero(line[:,int(anchor_u)-x1]);anchor_v=float(ys.min()) if len(ys)>10 else 0.
   ropes=[o for o in obs if o['role']=='rope' and abs((o['box'][0]+o['box'][2])/2-u)<rp]
   if ropes:
    rope=max(ropes,key=lambda o:o['score']);ry,rx=np.nonzero(rope['mask']);upper=ry<=np.percentile(ry,3);anchor_u=float(np.median(rx[upper]));anchor_v=float(np.min(ry))
   ar=rays([[anchor_u,anchor_v]],camera)[0];at=((np.array(target['position'])-eye)@normal)/(ar@normal);anchor=eye+ar*at;length=float(np.linalg.norm(anchor-p));identifier=f'object_{len(objects):02}';mask_path=f'assets/{identifier}_mask.png';Image.fromarray(bob_obs['mask'].astype('uint8')*255).save(root/mask_path)
   objects.append(dict(id=identifier,label='hanging bob',shape='sphere',radius=float(R),size=[float(R*2)]*3,position=p.tolist(),yaw=0,mass=float(2500*4/3*np.pi*R**3),color_rgb=color_of(rgb,bob_obs['mask']),source_mask=mask_path,source_box_px=bob_obs['box'],material='metal'))
   gap=np.linalg.norm((np.array(target['position'])-p)[:2]);theta=float(np.clip(np.arcsin(np.clip((gap+target['size'][0]/2)/length,0,.9))+.12,.3,1.1));direction=(np.array(target['position'])-p)[:2];direction/=np.linalg.norm(direction)
   joints.append(dict(type='pendulum',object=identifier,anchor=anchor.tolist(),length=length,target=target['id'],release_angle=theta,direction=direction.tolist(),anchor_clipped=anchor_v<3,assumption='Coplanar bob/target interaction and visible hanging-line endpoint'))
 # Fixtures are excluded from dynamic-object hypotheses, but retained as complete static approximations.
 for fixture in fixtures:
  base,H,W=upright_geometry(fixture,camera);y,x=np.nonzero(fixture['mask']);widths=[]
  for row in range(int(y.min()),int(y.max())+1):
   xx=x[y==row];widths.append(xx.max()-xx.min()+1 if len(xx) else 0)
  widths=np.array(widths);thin=np.median(widths[:max(5,len(widths)//2)]);wide=np.flatnonzero(widths>thin*2);base_fraction=float(np.clip((len(widths)-wide.min())/len(widths),.04,.25)) if len(wide) else .12
  bh=H*base_fraction;pole_w=W*max(.05,min(.35,thin/max(widths.max(),1)));parts=[dict(id='fixture_base',position=[0,0,bh/2-H/2],size=[W,W*.45,bh],quaternion=[0,0,0,1],color_rgb=color_of(rgb,fixture['mask'])),dict(id='fixture_post',position=[0,0,bh+(H-bh)/2-H/2],size=[pole_w,pole_w,H-bh],quaternion=[0,0,0,1],color_rgb=color_of(rgb,fixture['mask']))];base[2]=H/2;fixture_mask=f'assets/fixture_{len(objects)}_mask.png';Image.fromarray(fixture['mask'].astype('uint8')*255).save(root/fixture_mask);objects.append(dict(id=f'fixture_{len(objects)}',label='fixed stand',source_mask=fixture_mask,source_box_px=fixture['box'],shape='compound',parts=parts,position=base.tolist(),size=[W,W*.45,H],mass=0,yaw=0,color_rgb=color_of(rgb,fixture['mask'])))
 rail_walls,rail_record=[],dict(status='disabled (table rails are not part of this release)',rail_masks=len(rails))
 world=dict(schema='viewforce.automatic_rigid.v1',objects=objects,static_visuals=rail_walls,table_rails=rail_record,metric_scale=metric_record,structured_fallback=structured_fallback,source_image='assets/original.jpg',camera=camera,support=boot['support'],surfaces=surfaces,floor_z=floor_z,joints=joints,automation=dict(manual_positions=False,manual_masks=False,per_image_constants=False),rejected=rejected,assumptions=['Nominal metric scale and physical properties are priors',camera_note,'Rotational chess silhouettes are approximate; no exact knight shape'],status='MULTIBODY_AUTOMATIC_REQUIRES_REVIEW',physics=dict(si_contact_units=True,internal_substep_s=1/1920,ground_friction=.45,ground_restitution=.02,object_friction=.3,object_restitution=.12,separate_ball_contacts=True),default_action='release_pendulum' if joints else 'push_car' if any(o['label']=='toy car' for o in objects) else 'nearest')
 audit=rgb.copy()
 for i,o in enumerate(objects):
  if o.get('source_mask'):
   mask=np.array(Image.open(root/o['source_mask']))>0;c,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);cv2.drawContours(audit,c,-1,(0,230,255),2);x,y=o['source_box_px'][:2];cv2.putText(audit,f'{i}: {o["label"]}',(int(x),max(14,int(y)-4)),cv2.FONT_HERSHEY_SIMPLEX,.45,(255,240,180),1)
 Image.fromarray(audit).save(root/'assets/perception_audit.jpg');world['accepted_instances_image']='assets/perception_audit.jpg'
 if board_fit is not None:
  from .scene_constraints import project_layout
  world['board_fit']=board_fit;world=project_layout(world,iterations=300,clearance=.0003)
 # V21 r20 tried reject_depth_contradictions here: it removed five true chess pieces and kept the cat paw
 # (paw_tool1 IoU .51 -> .41) and did not change mug, so it is not called. Kept for the record.
 from .support_initialization import ground_on_supports
 world=ground_on_supports(world)
 # V21: rolling resistance from the support's material class. The default linear damping .10 stops a ball
 # from 1 m/s in 5.4 m (~.009 g, felt/wood/hard floor). On soft/rough supports a constant rolling resistance
 # of .06 g is added (ball on short grass; putting green ~.065), applied only while the ball touches the
 # support and only to horizontal velocity. (r21 used linear damping .85 instead, which also slowed free fall.)
 SOFT=('grass','turf','lawn','sand','dirt','soil','carpet','rug','playing field','field','gravel','mud')
 # the material is read from every detected support (the working support is often a generic 'ground'):
 # soft if a soft-labelled support mask carries at least half of the object feet
 sup_label=(main or {}).get('label','') if isinstance(main,dict) else ''
 _feet=[np.clip(np.rint(foot(o)).astype(int),0,[w-1,h-1]) for o in physical]
 for _s in supports:
  if any(k in _s['label'] for k in SOFT) and _feet:
   _d=cv2.distanceTransform((~_s['mask'].astype(bool)).astype('uint8'),cv2.DIST_L2,3)
   if sum(_d[v,u]<=max(12,h*.05) for u,v in _feet)>=len(_feet)/2:sup_label=_s['label'];break
 if not _off('support_material') and any(k in sup_label for k in SOFT):
  world['physics']['ball_rolling_resistance_g']=.06;world['physics']['rolling_prior']=f'soft/rough support ({sup_label}): rolling resistance .06 g (horizontal, while touching the support)'
 else:world['physics']['rolling_prior']=f'hard/smooth or unknown support ({sup_label or "inferred"}): rolling resistance ~.01 g'
 from .ablation import off,active
 if not off('silhouette_fit'):  # V21: render-and-compare box fit against each object's own mask
  from .silhouette_fit import fit_boxes
  world=fit_boxes(world,{o['id']:np.array(Image.open(root/o['source_mask']))>0 for o in world['objects'] if o.get('source_mask') and o.get('mass',0)>0},detections_all)
 if active():world['ablation_off']=active()
 if (board_fit is None or world.get('silhouette_fit',{}).get('fitted')) and not off('overlap_separation'):  # V20: boards already get project_layout; V21: fitted board pieces may overlap again
  from .scene_constraints import separate_overlaps
  world=separate_overlaps(world)
 from .mass_properties import annotate_mass_properties
 world=annotate_mass_properties(world)
 (root/'world.json').write_text(json.dumps(world,indent=2));return world
