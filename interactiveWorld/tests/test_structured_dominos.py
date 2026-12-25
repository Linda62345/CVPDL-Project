import tempfile
import unittest
from pathlib import Path
import numpy as np
from compiler.structured_dominos import make_camera,project,ground,detect_arch,infer_chains,build_structured
from compiler.scene_constraints import project_layout

class StructuredTests(unittest.TestCase):
    def test_ground_projection_round_trip_at_two_camera_angles(self):
        points=np.array([[-.1,.8,0],[.2,1.3,0],[0,2,0]])
        for tilt in [.2,.6]:
            camera=make_camera(tilt,7,.066,900,832,480)
            np.testing.assert_allclose(ground(project(points,camera),camera),points,atol=1e-12)
    def test_whole_structure_mask_does_not_swallow_neighboring_chain(self):
        mask=np.zeros((150,220),bool);mask[20:40,30:130]=1;mask[35:120,30:50]=1;mask[35:120,110:130]=1
        boxes=[]
        for i,(x,y,w,h) in enumerate([(30,40,20,40),(30,80,20,40),(110,40,20,40),(110,80,20,40),(50,20,40,20),(90,20,40,20),(135,70,20,50)]):
            m=np.zeros_like(mask);m[y:y+h,x:x+w]=1;boxes.append(dict(label='domino',kind='box',box=[x,y,x+w,y+h],mask=m))
        arch=detect_arch(boxes,[dict(mask=mask,score=.9,label='arch')])
        self.assertIsNotNone(arch);self.assertNotIn(id(boxes[-1]),arch['member_source_ids']);self.assertEqual(len(arch['members']),6)
    def test_chain_order_does_not_close_or_invent_large_gaps(self):
        points=np.array([[0,0,0],[.04,0,0],[.08,0,0],[1,0,0]])
        chains,yaw=infer_chains(points,.066)
        self.assertEqual(sorted(map(len,chains)),[1,3]);self.assertEqual(sorted(sum(chains,[])),list(range(4)))
        np.testing.assert_allclose(points[3],[1,0,0])
    def test_oriented_footprints_preserve_separated_narrow_dominos(self):
        objects=[dict(shape='box',size=[.1,.01,.2],yaw=np.pi/4,position=[x,y,.1]) for x,y in [(0,0),(-.02,.02)]]
        world=dict(objects=objects,surfaces=[dict(boundary_world=[[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])])
        result=project_layout(world,clearance=.0002)
        self.assertEqual(result['layout_constraints']['max_position_correction_m'],0)
    def test_never_overwrite_previous_world(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'world.json';p.write_text('saved')
            with self.assertRaises(ValueError):build_structured(None,[],d,{})
            self.assertEqual(p.read_text(),'saved')

if __name__=='__main__':unittest.main()
