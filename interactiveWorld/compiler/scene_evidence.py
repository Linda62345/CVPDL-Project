"""Shared visible-evidence cleanup; no filenames, positions or expected counts."""
import cv2
import numpy as np

def reject_reflections(observations):
    kept=[];rejected=[]
    for o in observations:
        if o.get('label')!='rubber duck':kept.append(o);continue
        area=o['mask'].sum();reason=None
        for r in observations:
            if r.get('role')!='reflection' or r['score']<=o['score']:continue
            if (o['mask']&r['mask']).sum()/max(area,1)>.7:
                reason='Stronger explicit reflection hypothesis covers candidate';break
        if reason:rejected.append(dict(label=o['label'],box=o['box'],reason=reason))
        else:kept.append(o)
    return kept,rejected

def support_completion(mask,label):
    """Unbounded planar material holes may be occluders or another floor material."""
    out=mask.copy()
    if label in ['floor','ground','grass','map']:
        y,x=np.nonzero(mask)
        if len(x)>2:cv2.fillConvexPoly(out:=out.astype('uint8'),cv2.convexHull(np.c_[x,y].astype('int32')),1)
    return out.astype(bool)

def spurious_sphere(o):
    if o.get('label')!='ball' or o['score']>=.55:return False
    y,x=np.nonzero(o['mask'])
    return len(y)>0 and (y.max()-y.min()+1)/max(x.max()-x.min()+1,1)<.6


def save_instance_audit(rgb, objects, root):
    """Outline only saved accepted masks; never invent missing source evidence."""
    from pathlib import Path
    from PIL import Image
    root = Path(root)
    audit = rgb.copy()
    for i, obj in enumerate(objects):
        mask_path = obj.get('source_mask')
        if not mask_path:
            continue
        mask = np.array(Image.open(root / mask_path)) > 0
        contours, _ = cv2.findContours(mask.astype('uint8'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(audit, contours, -1, (0, 230, 255), 2)
        y, x = np.nonzero(mask)
        if len(x):
            cv2.putText(audit, f"{i}: {obj['label']}", (int(x.min()), max(14, int(y.min())-4)), cv2.FONT_HERSHEY_SIMPLEX, .45, (255, 240, 180), 1)
    relative = 'assets/perception_audit.jpg'
    Image.fromarray(audit).save(root / relative)
    return relative
