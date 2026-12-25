"""Bounded water-object compiler with explicit hydrostatic/drag priors.

No claim of fluid reconstruction: water is a flat infinite reservoir, objects
use a buoyant box envelope and fitted rigid contact; no waves or CFD coupling.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from .automatic_scene import compile_world,CONFIG,deduplicate_instances
from .scene_evidence import reject_reflections,save_instance_audit
from .multibody_scene import upright_geometry,color_of

def compile_floating(rgb,depth,raw,root):
    root=Path(root);(root/'assets').mkdir(parents=True)
    raw,rejected=reject_reflections(raw)
    ducks=[dict(o,kind='box') for o in raw if o['label']=='rubber duck']
    ducks,duplicates=deduplicate_instances(ducks,.6);rejected+=duplicates
    water=[dict(o,kind='support') for o in raw if o['role']=='water']
    if not ducks or not water:raise ValueError('No distinct floating objects and water evidence')
    support=max(water,key=lambda o:o['mask'].sum())
    cfg=dict(CONFIG,contact_depth_filter=False,max_support_gap_fraction=.5,allow_nonconvex_single_instances=True,retain_surfaces=False)
    boot=compile_world(rgb,depth,ducks+[support],root,cfg);camera=boot['camera'];objects=[]
    for obs in ducks:
        p,H,W=upright_geometry(obs,camera);D=W*.65;bh=H*.55;local_z=-H*.15;fraction=.35;volume=W*D*bh;mass=1000*volume*fraction
        p[2]=-local_z+bh*(.5-fraction)
        identifier=f'object_{len(objects):02}';mask=f'assets/{identifier}_mask.png';Image.fromarray(obs['mask'].astype('uint8')*255).save(root/mask)
        objects.append(dict(id=identifier,label='rubber duck',role='floating',shape='box',position=p.tolist(),size=[W,D,H],mass=float(mass),center_of_mass_local=[0,0,-H*.2],yaw=0,color_rgb=color_of(rgb,obs['mask']),source_mask=mask,source_box_px=obs['box'],buoyancy=dict(size=[W,D,bh],center_local=[0,0,local_z],density_kg_m3=1000,submerged_fraction_prior=fraction),appearance='Pending automatic shape reconstruction; do not present box as duck geometry'))
    Image.fromarray(rgb).save(root/'assets/original.jpg',quality=95)
    world=dict(schema='viewforce.automatic_rigid.v1',source_image='assets/original.jpg',camera=camera,support=boot['support'],objects=objects,static_visuals=[],surfaces=[],joints=[],floor_z=-max(o['size'][2] for o in objects)*3,water=dict(level_z=0,density_kg_m3=1000,horizontal_drag_per_s=1.5,vertical_drag_per_s=4,angular_drag_per_s=3,model='Flat hydrostatic buoyancy at four hull samples; linear drag, no waves/CFD'),physics=dict(si_contact_units=True,internal_substep_s=1/1920,ground_friction=.2,object_friction=.15,object_restitution=.08),automation=dict(manual_positions=False,manual_masks=False,per_image_constants=False,class_template=True),rejected=rejected,default_action='nearest',status='FLOATING_AUTOMATIC_REQUIRES_REVIEW',limits=['Camera and scale inferred from relative water depth; no metric truth','Buoyant envelopes/effective density are class priors; no hydrodynamic reconstruction'])
    world['accepted_instances_image']=save_instance_audit(rgb,objects,root)
    (root/'world.json').write_text(json.dumps(world,indent=2));return world


def refresh_floating_envelopes(world):
    """Recompute hydrostatic envelopes after an automatic shape backend changes size."""
    import copy
    world=copy.deepcopy(world)
    for obj in world['objects']:
        if obj.get('role')!='floating':continue
        W,D,H=map(float,obj['size']);bh=H*.55;local_z=-H*.15;fraction=.35
        obj['buoyancy']=dict(size=[W,D,bh],center_local=[0,0,local_z],density_kg_m3=1000,submerged_fraction_prior=fraction)
        obj['mass']=1000*W*D*bh*fraction;obj['position'][2]=world['water']['level_z']-local_z+bh*(.5-fraction)
        obj['center_of_mass_local']=[0,0,-H*.2];obj['collision_proxy']='fitted_box';obj['collision_proxy_reason']='Coarse buoyant hull envelope, independent of visual mesh details'
    return world
