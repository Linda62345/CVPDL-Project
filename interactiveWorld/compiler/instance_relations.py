"""Resolve overlapping semantic proposals before allocating physical bodies.

Only visible-mask relationships are used. This is not amodal completion and must
not be used to reject truly hidden objects from an evaluation ground truth.
"""
from .ablation import off as _ablate
import numpy as np


def resolve_instance_relations(observations, containment=.88, part_ratio=.55,
                               support_iou=.7):
    kept=[];rejected=[];support_conflicts={}
    # Resolve surface duplicates first. A rejected whole-board proposal must
    # never become the parent of every small piece visible on that board.
    for i,o in enumerate(observations):
        if o['kind']=='support':continue
        area=int(o['mask'].sum())
        for j,p in enumerate(observations):
            if p['kind']!='support':continue
            other=int(p['mask'].sum());inter=int(np.count_nonzero(o['mask']&p['mask']))
            if inter/max(area+other-inter,1)>=support_iou:
                support_conflicts[i]=j;break
    # V20: a mask that covers several other proposals which together fill most of it is a
    # group outline (a whole stack or row), not one more rigid body; keep the members.
    groups={}
    for i,o in enumerate(observations):
        if o['kind']=='support':continue
        area=int(o['mask'].sum());members=[]
        for j,p in enumerate(observations):
            if i==j or p['kind']=='support':continue
            other=int(p['mask'].sum())
            if other<=area*part_ratio and np.count_nonzero(o['mask']&p['mask'])/max(other,1)>=containment:members.append(j)
        if len(members)>=2 and not _ablate('group_mask'):
            union=np.zeros_like(o['mask'],bool)
            for j in members:union|=observations[j]['mask'].astype(bool)
            if np.count_nonzero(union&o['mask'])/max(area,1)>=.5:groups[i]=members
    for i,o in enumerate(observations):
        if o['kind']=='support':kept.append(o);continue
        area=int(o['mask'].sum());reason=None;parent=None
        if i in groups:
            rejected.append(dict(proposal=i,label=o['label'],reason='group mask covering several detected objects',members=groups[i]));continue
        if i in support_conflicts:
            parent=support_conflicts[i];reason='dynamic proposal duplicates a support surface'
        for j,p in enumerate(observations):
            if reason or i==j or j in support_conflicts or j in groups:continue
            other=int(p['mask'].sum());inter=int(np.count_nonzero(o['mask']&p['mask']))
            if not inter:continue
            if p['kind']=='support':
                if inter/max(area+other-inter,1)>=support_iou:
                    reason='dynamic proposal duplicates a support surface';parent=j;break
            elif area<=other*part_ratio and inter/max(area,1)>=containment:
                # A small ball mask inside a complete chess piece is a visible
                # part, not a second rigid body. Do not remove adjacent masks.
                if p['score']>=o['score']*.7:
                    reason='contained visible part of a larger object';parent=j;break
        if reason:
            rejected.append(dict(proposal=i,label=o['label'],reason=reason,
                                 parent_proposal=parent,parent_label=observations[parent]['label']))
        else:kept.append(o)
    return kept,rejected


def merge_tiny_upright_fragments(rgb,observations,role='lathe'):
    """Associate a small connected head fragment with a larger upright mask.

    Uses relative size, upper-body alignment, pixel distance and observed color.
    This is a visible-fragment association prior, not hidden-object recovery.
    """
    import cv2
    items=[dict(o) for o in observations];ids=[i for i,o in enumerate(items) if o.get('role')==role]
    if not ids:return items,[]
    median=float(np.median([items[i]['box'][3]-items[i]['box'][1] for i in ids]));removed=set();records=[]
    for i in sorted(ids,key=lambda i:items[i]['mask'].sum()):
        a=items[i];H=a['box'][3]-a['box'][1]
        if i in removed or H>=median*.35:continue
        cy=(a['box'][1]+a['box'][3])/2;distance=cv2.distanceTransform((~a['mask'].astype(bool)).astype('uint8'),cv2.DIST_L2,3);candidates=[];color=np.median(rgb[a['mask'].astype(bool)],axis=0)
        for j in ids:
            if j==i or j in removed:continue
            b=items[j];bh=b['box'][3]-b['box'][1];bw=b['box'][2]-b['box'][0]
            if bh<H*2.5 or cy>b['box'][1]+bh*.45:continue
            gap=float(distance[b['mask'].astype(bool)].min());delta=float(np.linalg.norm(color-np.median(rgb[b['mask'].astype(bool)],axis=0)))
            if gap<=max(1,bw*.08) and delta<65:candidates.append((gap,j))
        if not candidates:continue
        gap,j=min(candidates);union=items[j]['mask'].astype(bool)|a['mask'].astype(bool);y,x=np.nonzero(union);items[j]=dict(items[j],mask=union,box=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]);removed.add(i);records.append(dict(label=a['label'],box=a['box'],reason='Small connected upper-body fragment merged into a larger upright instance',parent_label=items[j]['label'],gap_px=gap,association_is_prior=True))
    return [o for i,o in enumerate(items) if i not in removed],records
