"""Turn automatically reconstructed structure parts into one movable compound.

The segmentation is not evidence of free-standing brick contacts. This bounded
model assumes the reconstructed parts are rigidly bonded. No scripted tipping.
"""
import copy
import numpy as np
from scipy.spatial.transform import Rotation


def enable_compound_arch(world,density=550.):
    world=copy.deepcopy(world)
    if not np.isfinite(density) or density<=0:raise ValueError('Positive density prior required')
    parts=[p for p in world.get('static_visuals',[]) if p.get('collision') and (p.get('structure_id')=='arch' or p.get('id','').startswith('arch'))]
    if not parts:return world
    volumes=np.array([np.prod(p['size']) for p in parts]);positions=np.array([p['position'] for p in parts]);center=np.average(positions,axis=0,weights=volumes);vertices=[];relative=[]
    signs=np.array([[x,y,z] for x in [-1,1] for y in [-1,1] for z in [-1,1]])
    for p in parts:
        q=p.get('quaternion',Rotation.from_euler('z',p.get('yaw',0)).as_quat().tolist());v=(signs*np.array(p['size'])/2)@Rotation.from_quat(q).as_matrix().T+np.array(p['position'])-center;vertices.extend(v)
        relative.append(dict(p,position=(np.array(p['position'])-center).tolist(),quaternion=q))
    half=np.max(np.abs(vertices),axis=0)
    assembly=dict(id='reconstructed_arch',label='arch assembly',shape='compound',position=center.tolist(),size=(half*2).tolist(),yaw=0,mass=float(volumes.sum()*density),parts=relative,color_rgb=[190,180,130],density_prior=density,provenance='Volume-weighted center and mass from automatically inferred parts; rigidly bonded movable compound; no per-image coordinates',physical_model='rigid_compound_not_independent_bricks')
    world['objects'].append(assembly);ids={p['id'] for p in parts};world['static_visuals']=[p for p in world.get('static_visuals',[]) if p['id'] not in ids]
    world.setdefault('arch_fit',{}).update(motion='whole_compound',fixed=False,dynamic_collapse=False,whole_structure_can_tip=True,physical_model='Rigidly bonded compound; hidden depth and density are priors')
    world.setdefault('limits',[]).append('Arch moves and tips as one bonded rigid compound; independent brick collapse is not reconstructed')
    return world
