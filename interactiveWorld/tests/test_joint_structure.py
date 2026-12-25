import unittest
import numpy as np
from compiler.joint_structure import path_graph,signed_overlap,coverage_residual,remove_repeated_parts

class JointStructureTests(unittest.TestCase):
    def test_path_starts_at_endpoint_even_when_ball_is_nearest_middle(self):
        p=np.array([[.03,0,0],[0,0,0],[.06,0,0],[.09,0,0]])
        paths,_,_=path_graph(p,.066,[[0,0]],[[50,50],[70,70],[90,90],[100,100]])
        self.assertEqual(len(paths),1);self.assertIn(paths[0][0],[1,3]);self.assertEqual(set(paths[0]),set(range(4)))
    def test_branch_candidates_retained_once(self):
        p=np.array([[0,0,0],[.03,0,0],[.06,0,0],[.03,.02,0],[1,1,0]])
        paths,_,_=path_graph(p,.066);flat=sum(paths,[])
        self.assertEqual(sorted(flat),list(range(5)));self.assertEqual(len(flat),len(set(flat)))
    def test_rotated_rectangle_contact_separation_and_overlap(self):
        angle=np.pi/4;n=np.array([-np.sin(angle),np.cos(angle)])
        for gap,expected in [(.03,-.01),(.02,0),(.01,.01)]:
            depth=signed_overlap(np.array([[0,0],n*gap]),np.array([angle,angle]),np.array([[.1,.02],[.1,.02]]),np.array([[0,1]]))[0]
            self.assertAlmostEqual(depth,expected,places=9)
    def test_visible_outline_coverage_allows_hidden_extent(self):
        uv=np.array([[0,0],[10,0],[10,20],[0,20]])
        np.testing.assert_allclose(coverage_residual(uv,np.array([[1,1],[8,5],[4,10]])),0)
        self.assertGreater(coverage_residual(uv,np.array([[14,4]]))[0],3)
    def test_footprint_duplicate_filter_keeps_neighboring_real_piece(self):
        mask=np.ones((12,12),bool);obs=[dict(mask=mask,box=[0,0,12,12],score=.9,amodal_completion=False),dict(mask=mask,box=[0,0,12,5],score=.5,amodal_completion=True),dict(mask=mask,box=[4,0,16,12],score=.8,amodal_completion=False)]
        keep,rejected=remove_repeated_parts(obs,np.array([[0,0,0],[.002,0,0],[.03,0,0]]),np.array([.027,.011,.066]))
        self.assertEqual(keep,[0,2]);self.assertEqual(len(rejected),1)

    def test_whole_mask_arch_has_supported_candidates_without_part_annotations(self):
        from compiler.joint_structure import arch_union,stack_arch_candidates
        from compiler.structured_dominos import make_camera,project
        from scipy.spatial.transform import Rotation
        import tempfile
        camera=make_camera(.35,8,.066,500,400,300);objects=[]
        for x in [-.09,.09]:
            for k in range(4):objects.append(dict(position=[x,1.,.015+k*.03],size=[.05,.02,.03],quaternion=[0,0,0,1]))
        objects.append(dict(position=[0,1.,.135],size=[.23,.02,.03],quaternion=[0,0,0,1]))
        mask=arch_union(objects,camera,(300,400));feet=project(np.array([[-.09,1,0],[.09,1,0]]),camera)
        arch=dict(semantic_mask=mask,feet=feet.tolist())
        with tempfile.TemporaryDirectory() as d:candidates=stack_arch_candidates(arch,camera,np.array([.027,.011,.066]),np.zeros((300,400,3),'uint8'),d)
        self.assertTrue(candidates)
        self.assertTrue(any(not c[2]['support']['unsupported_parts'] for c in candidates))
        self.assertGreater(max(c[2]['mask_iou'] for c in candidates),.45)

if __name__=='__main__':unittest.main()
