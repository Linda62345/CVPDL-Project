"""Occlusion-aware square support fit from three visible corner hypotheses.

The support mask is observed, the completed quad is inferred. Intrinsics and
metric side length remain shared priors; no photo coordinates are accepted.
"""
import cv2,numpy as np
from .multibody_scene import quad_mask

def _fit_square_support(mask,image_size,feet=None,side=.5,focal_factor=1.2,aspect=1.):
 W,H=image_size;q=quad_mask(mask).astype(float);f=focal_factor*max(W,H);K=np.array([[f,0,W/2],[0,f,H/2],[0,0,1]],float);a,b=side*aspect,side;world=np.array([[-a/2,b/2,0],[a/2,b/2,0],[a/2,-b/2,0],[-a/2,-b/2,0]],float);y,x=np.nonzero(mask);sample=np.c_[x,y][::max(1,len(x)//400)];hull=cv2.convexHull(np.ascontiguousarray(sample,dtype='float32'));hullarea=max(cv2.contourArea(hull),1);feet=np.asarray(feet,float).reshape(-1,2) if feet is not None else np.empty((0,2));candidates=[]
 for missing in range(4):
  ids=[i for i in range(4) if i!=missing]
  for reverse in [False,True]:
   pts=world[[0,3,2,1]] if reverse else world
   try:n,rs,ts=cv2.solveP3P(pts[ids],q[ids],K,None,flags=cv2.SOLVEPNP_AP3P)
   except cv2.error:continue
   for r,t in zip(rs,ts):
    R=cv2.Rodrigues(r)[0];eye=(-R.T@t).ravel();depth=(pts@R.T+t.ravel())[:,2]
    if eye[2]<=side*.025 or eye[2]>side*8 or min(depth)<=0:continue
    uv=cv2.projectPoints(pts,r,t,K,None)[0][:,0];poly=np.ascontiguousarray(uv,dtype='float32')
    if not cv2.isContourConvex(poly):continue
    area=cv2.contourArea(poly)
    if area<hullarea*.85 or area>hullarea*3:continue
    outside=np.array([max(0,-cv2.pointPolygonTest(poly,p.tolist(),True)) for p in sample]);fp=np.array([max(0,-cv2.pointPolygonTest(poly,p.tolist(),True)) for p in feet]);overflow=np.maximum(-uv,0)+np.maximum(uv-[W,H],0);score=float(np.sqrt(np.mean(outside**2))/H*12+(np.sqrt(np.mean(fp**2))/H*8 if len(fp) else 0)+.08*area/hullarea+np.linalg.norm(overflow)/max(W,H))
    camera=dict(position=eye.tolist(),right=R[0].tolist(),down=R[1].tolist(),forward=R[2].tolist(),image_size=[W,H],focal_px=f,target=[0,0,0],estimation='Automatic3-corner square completion under mask occlusion; nominal0.5m side and focal prior')
    candidates.append(dict(score=score,quad=uv.tolist(),missing_corner=missing,reverse=reverse,camera=camera,mask_outside_rms_px=float(np.sqrt(np.mean(outside**2))),foot_outside_rms_px=float(np.sqrt(np.mean(fp**2))) if len(fp) else None,area_ratio=area/hullarea))
 if not candidates:raise ValueError('No valid occluded square hypothesis')
 candidates.sort(key=lambda x:x['score']);best=candidates[0];return best['camera'],np.array(best['quad'],float),dict(method='P3P candidate selection with source-mask coverage and support-foot agreement',observed_quad_hint=q.tolist(),selected={k:v for k,v in best.items() if k!='camera'},candidates=[{k:v for k,v in c.items() if k!='camera'} for c in candidates],hidden_corner_inferred=True,metric_scale_observed=False)


def fit_square_support(mask,image_size,feet=None,side=.5,aspect=1.):
 results=[]
 for factor in [.6,.8,1.2,1.5,2.,3.,5.]:
  try:
   camera,q,report=_fit_square_support(mask,image_size,feet,side,factor,aspect);score=report['selected']['score']+.01*abs(np.log(factor/1.2));results.append((score,camera,q,report,factor))
  except ValueError:continue
 if not results:raise ValueError('No valid focal/corner hypothesis')
 results.sort(key=lambda x:x[0]);score,camera,q,report,factor=results[0];report['focal_search']=dict(selected_factor=factor,criterion='Source-mask coverage, generic whole-object feet, mild focal prior',candidates=[dict(factor=x[4],score=x[0],foot_outside_rms_px=x[3]['selected']['foot_outside_rms_px']) for x in results]);return camera,q,report


def fit_rectangle_support(mask,image_size,feet=None,short_side=1.27,aspect=2.):
 """V20 experiment: the same occlusion-aware fit for a rectangle of known aspect
 (regulation pool table play area is 2:1). Both image orientations are tried."""
 best=None
 for asp in [aspect,1/aspect]:
  try:
   camera,q,report=fit_square_support(mask,image_size,feet,short_side if asp>1 else short_side*aspect,asp);score=report['selected']['score']
   if best is None or score<best[0]:best=(score,camera,q,dict(report,aspect=asp))
  except ValueError:continue
 if best is None:raise ValueError('No valid rectangle hypothesis')
 return best[1],best[2],best[3]
