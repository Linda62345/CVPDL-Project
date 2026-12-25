"""Conservative support initialization from world geometry, never image IDs.

Avoid starting dynamic bodies embedded in raised support polygons. This is an
initialization prior, not a proof of stable equilibrium or accurate hidden shape.
"""
import copy
import cv2
import numpy as np

def ground_on_supports(world):
    result=copy.deepcopy(world);changes=[]
    hanging={j['object'] for j in result.get('joints',[]) if j.get('type')=='pendulum'}
    for obj in result['objects']:
        if obj.get('mass',0)<=0 or obj['id'] in hanging:continue
        p=np.asarray(obj['position'],float);size=np.asarray(obj['size'],float)
        if obj['shape'] not in ['sphere','box','lathe','mesh']:continue
        half_z=obj.get('radius',size[2]/2)
        radius=obj.get('radius',float(np.linalg.norm(size[:2])/2))
        bottom=p[2]-half_z;target=float(result.get('floor_z',0));supports=[]
        for surface in result.get('surfaces',[]):
            polygon=np.ascontiguousarray(np.asarray(surface['boundary_world'],np.float32)[:,:2])
            top=float(surface.get('top_z',np.asarray(surface['boundary_world'])[:,2].mean()))
            distance=cv2.pointPolygonTest(polygon,tuple(map(float,p[:2])),True)
            if distance>=-radius and bottom<top:
                target=max(target,top);supports.append(surface['id'])
        lift=max(0.,target-bottom)
        if lift>1e-8:
            obj['position'][2]+=lift
            changes.append(dict(object=obj['id'],lift_m=lift,supports=supports,rule='Conservative projected footprint clearance; no per-image coordinates'))
    result['support_initialization']=dict(changes=changes,assumption='Upright rigid bodies initialized above intersecting raised support footprints; hanging bodies excluded')
    return result
