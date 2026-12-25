"""Bound convex collision complexity, preserving visual meshes and observations."""
import argparse
import json
from pathlib import Path
import shutil
import numpy as np
from scipy.spatial import ConvexHull


def reduce_part(part,limit=48):
    points=np.array(part['vertices'],dtype=float)
    if len(points)<=limit:return part,dict(before=len(points),after=len(points),max_inscribed_error_m=0.)
    chosen=list(dict.fromkeys([int(np.argmin(points[:,i])) for i in range(3)]+[int(np.argmax(points[:,i])) for i in range(3)]))
    distances=np.min(np.sum((points[:,None,:]-points[chosen][None,:,:])**2,axis=2),axis=1)
    while len(chosen)<limit:
        index=int(np.argmax(distances))
        if distances[index]<1e-20:break
        chosen.append(index);distances=np.minimum(distances,np.sum((points-points[index])**2,axis=1))
    vertices=points[chosen];hull=ConvexHull(vertices)
    error=float(max(0,np.max(points@hull.equations[:,:3].T+hull.equations[:,3])))
    return dict(vertices=vertices.tolist(),faces=hull.simplices.tolist()),dict(before=len(points),after=len(vertices),max_inscribed_error_m=error)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--world',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.out.exists():raise ValueError('Fresh output required')
    shutil.copytree(a.world.parent,a.out);world=json.loads(a.world.read_text());diagnostics=[]
    for obj in world['objects']:
        if obj['shape']!='mesh':continue
        parts=[];records=[]
        for part in obj['collision_parts']:
            reduced,record=reduce_part(part);parts.append(reduced);records.append(record)
        obj['collision_parts']=parts;diagnostics.append(dict(object=obj['id'],parts=records))
    world['collision_reduction']=dict(method='Axis extrema plus farthest point convex proxy, max 48 vertices per part',visual_mesh_modified=False,diagnostics=diagnostics)
    (a.out/'world.json').write_text(json.dumps(world,indent=2));print(json.dumps(diagnostics))
