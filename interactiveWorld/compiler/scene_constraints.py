"""Shared support/containment/non-overlap projection for automatically built worlds."""
import copy
import numpy as np
from scipy.spatial import ConvexHull


def project_layout(input_world,iterations=240,clearance=.001):
    world=copy.deepcopy(input_world);objects=world['objects'];positions=np.array([o['position'][:2] for o in objects]);original=positions.copy();polygons=[];normals=[]
    for o in objects:
        if o['shape']=='mesh' and o.get('collision_proxy')!='fitted_box':p=np.array([v[:2] for part in o['collision_parts'] for v in part['vertices']])
        elif o['shape']=='sphere':
            angles=np.linspace(0,2*np.pi,20,endpoint=False);p=np.column_stack([np.cos(angles),np.sin(angles)])*o['radius']
        else:
            a,b=np.array(o['size'][:2])/2;p=np.array([[-a,-b],[a,-b],[a,b],[-a,b]]);yaw=o.get('yaw',0);p=p@np.array([[np.cos(yaw),np.sin(yaw)],[-np.sin(yaw),np.cos(yaw)]])
        p=p[ConvexHull(p).vertices];edges=np.roll(p,-1,axis=0)-p;axes=np.column_stack([-edges[:,1],edges[:,0]]);axes/=np.linalg.norm(axes,axis=1,keepdims=True);polygons.append(p);normals.append(axes)
    board=np.array(world['surfaces'][0]['boundary_world'],dtype=float)[:,:2];board=board[ConvexHull(board).vertices];edges=np.roll(board,-1,axis=0)-board;n=np.column_stack([-edges[:,1],edges[:,0]]);n/=np.linalg.norm(n,axis=1,keepdims=True);offset=(n*board).sum(1)
    constraints=[offset-np.min(p@n.T,axis=0)+clearance for p in polygons];pairs=[]
    for i in range(len(objects)):
        for j in range(i):
            axes=np.concatenate([normals[i],normals[j]]);pi=polygons[i]@axes.T;pj=polygons[j]@axes.T;pairs.append((i,j,axes,pi.min(0),pi.max(0),pj.min(0),pj.max(0)))
    def penetration(pair):
        i,j,axis,ai,bi,aj,bj=pair;ti=axis@positions[i];tj=axis@positions[j];overlap=np.minimum(bi+ti,bj+tj)-np.maximum(ai+ti,aj+tj)
        if overlap.min()<=clearance:return 0.,None
        k=int(np.argmin(overlap));direction=axis[k].copy()
        if direction@(positions[i]-positions[j])<0:direction=-direction
        return float(overlap[k]),direction
    before=[penetration(pair)[0] for pair in pairs];completed=0
    for step in range(iterations):
        for i,required in enumerate(constraints):
            for normal,d in zip(n,required):
                gap=d-normal@positions[i]
                if gap>0:positions[i]+=normal*gap
        maximum=0.
        for pair in pairs:
            depth,direction=penetration(pair);maximum=max(maximum,depth)
            if depth>clearance:
                i,j=pair[:2];delta=direction*(depth+clearance)*.505;positions[i]+=delta;positions[j]-=delta
        completed=step+1
        inside=all(np.min(n@p-constraints[i])>=-1e-5 for i,p in enumerate(positions))
        if maximum<=clearance and inside:break
    after=[penetration(pair)[0] for pair in pairs]
    for o,p in zip(objects,positions):o['position'][:2]=p.tolist()
    world['layout_constraints']=dict(method='Shared convex XY support containment and separating-axis non-overlap projection',iterations=completed,clearance_m=clearance,
        max_penetration_before_m=max(before,default=0),max_penetration_after_m=max(after,default=0),max_position_correction_m=float(np.max(np.linalg.norm(positions-original,axis=1))),
        original_xy=original.tolist(),contained=all(np.min(n@p-constraints[i])>=-1e-5 for i,p in enumerate(positions)),converged=max(after,default=0)<=clearance,
        warning='Conservative full-shape XY proxy; contact-consistent does not establish photo fidelity')
    return world
