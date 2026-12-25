"""Metric scale from objects of standard size (V20, shared rule, no per-photo values).

Relative depth fixes the scene only up to an unknown scale. Before V20 every
relative-depth scene assumed its typical object spans 9 cm, so two golf balls
became 12 cm spheres. Some categories have a regulated size; when the fixed
concept bank names one, the camera height is rescaled so that their measured
diameter matches the standard. Every world quantity in the multibody compiler is
derived from the camera rays, so scaling the eye about the support plane is an
exact similarity of the scene and leaves the image projection unchanged.

The priors are category facts, not tuned to any photo. Scenes with no
standard-size object keep the old nominal prior and say so in the record.
"""
import cv2,numpy as np
from .structured_dominos import rays

# Diameters in metres (regulation or common manufacture).
SIZE_PRIORS={
 'billiard ball':.0572,'pool ball':.0572,
 'golf ball':.0427,
 'tennis ball':.067,
 'soccer ball':.22,
 'basketball':.239,
 'softball':.097,
}
GENERIC={'ball'}  # names that carry no size and never compete with a specific category
MAX_SPREAD=1.25  # disagreement (interquartile ratio of implied scale) above which the evidence is reported as inconsistent
AMBIGUITY=.10   # another size-carrying name within this score margin -> category unclear, no vote
MIN_CHANGE=.03   # |log s| below this leaves the camera untouched


def sphere_radius(mask,camera,z0=0.):
 """Radius of a sphere resting on z=z0 seen as `mask` (same equation as the compiler)."""
 cs,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 if not cs:return None
 (u,v),rp=cv2.minEnclosingCircle(max(cs,key=cv2.contourArea));ray=rays([[u,v]],camera)[0];eye=np.array(camera['position']);k=rp/camera['focal_px'];t=(eye[2]-z0)/(k-ray[2])
 return float(k*t) if t>0 and k*t>0 else None


def _iou(a,b):
 i=np.count_nonzero(a&b);return i/max(np.count_nonzero(a|b),1)


def known_size_scale(raw,kept,camera,z0=0.):
 """Return (scale, record). `raw` = all perceived instances (any label for the same
 ball may have won deduplication); `kept` = accepted physical instances. A raw
 instance counts only if it is a sphere with a size prior that overlaps a kept sphere."""
 votes={};ambiguous=[]
 for o in raw:
  prior=SIZE_PRIORS.get(o['label'])
  if prior is None or o.get('role')!='sphere':continue
  match=[i for i,k in enumerate(kept) if k.get('role')=='sphere' and _iou(o['mask'],k['mask'])>.5]
  if not match:continue
  rivals=[p for p in raw if p is not o and p.get('role')=='sphere' and p['label'] not in GENERIC and p['label']!=o['label'] and _iou(o['mask'],p['mask'])>.5]
  if any(p.get('score',0)>o.get('score',0) for p in rivals):continue  # a more confident specific name (e.g. melon) wins
  if any(p['label'] in SIZE_PRIORS and abs(SIZE_PRIORS[p['label']]/prior-1)>.1 and p.get('score',0)>=o.get('score',0)-AMBIGUITY for p in rivals):
   ambiguous.append(dict(label=o['label'],box=[float(x) for x in o['box']],rivals=sorted({p['label'] for p in rivals if p['label'] in SIZE_PRIORS})));continue  # e.g. softball vs tennis ball
  r=sphere_radius(o['mask'],camera,z0)
  if r is None:continue
  e=dict(label=o['label'],box=[float(x) for x in o['box']],score=float(o.get('score',0)),measured_diameter_m=2*r,prior_diameter_m=prior,implied_scale=prior/(2*r))
  key=match[0];kept[key].setdefault('size_class',o['label'])
  if key not in votes or e['score']>votes[key]['score']:votes[key]=e  # one vote per physical ball
 used=list(votes.values())
 if not used:
  status='standard-size category ambiguous; nominal 9 cm object prior kept' if ambiguous else 'no standard-size object; nominal 9 cm object prior kept'
  return 1.,dict(status=status,evidence=[],ambiguous=ambiguous)
 s=np.array([e['implied_scale'] for e in used]);scale=float(np.median(s));spread=float(np.percentile(s,75)/np.percentile(s,25))
 status='applied' if abs(np.log(scale))>=MIN_CHANGE else 'within tolerance; camera unchanged'
 if spread>MAX_SPREAD:status+=' (inconsistent evidence: spread %.2f)'%spread
 return (scale if status.startswith('applied') else 1.),dict(status=status,scale=scale,spread=spread,votes=len(used),evidence=used,ambiguous=ambiguous,priors_m=SIZE_PRIORS,rule='only when the size-carrying name is the most confident specific name of that instance; median over standard-size spheres of prior/measured diameter; eye rescaled about the support plane')


def scaled_camera(camera,scale):
 c=dict(camera)
 for key in ['position','target']:
  if key in c:c[key]=(np.array(camera[key],float)*scale).tolist()
 c['estimation']=str(camera.get('estimation',''))+'; metric scale from standard-size objects x%.3f'%scale
 return c
