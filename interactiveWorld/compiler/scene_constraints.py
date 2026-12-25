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


def separate_overlaps(input_world,iterations=200,clearance=.0005):
    """V20: remove initial interpenetration between dynamic bodies for worlds without a board polygon.

    Separating-axis XY projection on footprints, applied only to pairs whose vertical extents overlap
    (stacked bodies are not pushed apart). Hanging and static bodies are not moved."""
    world=copy.deepcopy(input_world);objects=world['objects']
    hanging={j['object'] for j in world.get('joints',[])}
    idx=[k for k,o in enumerate(objects) if o.get('mass',0)>0 and o['id'] not in hanging and o['shape'] in ('box','sphere','lathe')]
    if len(idx)<2:return world
    def footprint(o):
        if o['shape']=='sphere':
            a=np.linspace(0,2*np.pi,16,endpoint=False);return np.column_stack([np.cos(a),np.sin(a)])*o['radius']
        if o['shape']=='lathe':
            r=max(p[0] for p in o['profile']);a=np.linspace(0,2*np.pi,12,endpoint=False);return np.column_stack([np.cos(a),np.sin(a)])*r
        a,b=np.array(o['size'][:2])/2;yaw=o.get('yaw',0);p=np.array([[-a,-b],[a,-b],[a,b],[-a,b]]);return p@np.array([[np.cos(yaw),np.sin(yaw)],[-np.sin(yaw),np.cos(yaw)]])
    def zrange(o):
        h=o.get('radius',o['size'][2]/2);return o['position'][2]-h,o['position'][2]+h
    polys={k:footprint(objects[k]) for k in idx};axes={}
    for k,p in polys.items():
        e=np.roll(p,-1,0)-p;n=np.column_stack([-e[:,1],e[:,0]]);axes[k]=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
    pos={k:np.array(objects[k]['position'][:2],float) for k in idx};orig={k:v.copy() for k,v in pos.items()}
    pairs=[(i,j) for a,i in enumerate(idx) for j in idx[:a] if min(zrange(objects[i])[1],zrange(objects[j])[1])-max(zrange(objects[i])[0],zrange(objects[j])[0])>.001]
    def pen(i,j):
        ax=np.concatenate([axes[i],axes[j]]);pi=polys[i]@ax.T+ax@pos[i];pj=polys[j]@ax.T+ax@pos[j];ov=np.minimum(pi.max(1) if False else pi.max(0),pj.max(0))-np.maximum(pi.min(0),pj.min(0))
        if ov.min()<=clearance:return 0.,None
        k=int(np.argmin(ov));d=ax[k].copy()
        if d@(pos[i]-pos[j])<0:d=-d
        return float(ov[k]),d
    before=max([pen(i,j)[0] for i,j in pairs],default=0.);steps=0
    for steps in range(1,iterations+1):
        worst=0.
        for i,j in pairs:
            depth,d=pen(i,j);worst=max(worst,depth)
            if depth>clearance:pos[i]+=d*(depth+clearance)*.505;pos[j]-=d*(depth+clearance)*.505
        if worst<=clearance:break
    after=max([pen(i,j)[0] for i,j in pairs],default=0.)
    for k in idx:objects[k]['position'][:2]=pos[k].tolist()
    world['overlap_separation']=dict(method='XY separating-axis projection for vertically overlapping dynamic pairs',iterations=steps,max_penetration_before_m=before,max_penetration_after_m=after,
        max_position_correction_m=float(max(np.linalg.norm(pos[k]-orig[k]) for k in idx)))
    return world
