"""V20 shared rules: group masks, overlap separation."""
import numpy as np
from compiler.instance_relations import resolve_instance_relations
from compiler.scene_constraints import separate_overlaps


def _box(h,w,y0,y1,x0,x1):
    m=np.zeros((h,w),bool);m[y0:y1,x0:x1]=True;return m


def test_group_mask_dropped_members_kept():
    a=dict(label='block',kind='box',score=.9,mask=_box(100,100,50,90,10,45));b=dict(label='block',kind='box',score=.9,mask=_box(100,100,50,90,50,90))
    g=dict(label='stack',kind='box',score=.95,mask=_box(100,100,48,92,8,92))
    kept,rej=resolve_instance_relations([a,b,g])
    assert [o['label'] for o in kept]==['block','block'] and rej[0]['reason'].startswith('group mask')


def test_small_part_inside_object_is_not_a_group():
    piece=dict(label='piece',kind='box',score=.9,mask=_box(100,100,10,90,30,70));part=dict(label='bob',kind='sphere',score=.5,mask=_box(100,100,20,28,45,53))
    kept,rej=resolve_instance_relations([piece,part])
    assert any(o['label']=='piece' for o in kept)


def test_overlaps_separated_but_stacks_untouched():
    box=lambda i,x,z:dict(id=i,shape='box',size=[.1,.1,.1],position=[x,0.,z],yaw=0.,mass=1.)
    w=dict(objects=[box('a',0.,.05),box('b',.06,.05),box('c',0.,.15)],joints=[])
    out=separate_overlaps(w);p={o['id']:o['position'] for o in out['objects']}
    assert abs(p['b'][0]-p['a'][0])>=.0999 and out['overlap_separation']['max_penetration_after_m']<=.0005
    assert abs(p['c'][0]-p['a'][0])<abs(p['b'][0]-p['a'][0])  # stacked box is not pushed out as a side neighbour
