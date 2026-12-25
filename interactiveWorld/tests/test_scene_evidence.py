import unittest
import numpy as np
from compiler.scene_evidence import reject_reflections,support_completion,spurious_sphere
class SceneEvidenceTests(unittest.TestCase):
    def test_reflection_never_becomes_a_second_body(self):
        real=np.zeros((50,60),bool);real[5:20,10:25]=1;mirror=np.zeros_like(real);mirror[25:40,10:25]=1
        raw=[dict(label='rubber duck',role='rigid',mask=real,score=.9,box=[10,5,25,20]),dict(label='rubber duck',role='rigid',mask=mirror,score=.4,box=[10,25,25,40]),dict(label='reflection',role='reflection',mask=mirror,score=.9,box=[10,25,25,40])]
        kept,rejected=reject_reflections(raw);self.assertEqual(sum(o['label']=='rubber duck' for o in kept),1);self.assertEqual(len(rejected),1)
    def test_unbounded_floor_material_gap_does_not_remove_supported_ball(self):
        mask=np.ones((80,100),bool);mask[25:55,25:60]=0
        self.assertTrue(support_completion(mask,'grass')[40,40]);self.assertFalse(support_completion(mask,'table')[40,40])
    def test_specific_confident_ball_not_rejected_as_flat_generic_fragment(self):
        m=np.zeros((20,30),bool);m[6:10,4:24]=1
        self.assertTrue(spurious_sphere(dict(label='ball',score=.4,mask=m)));self.assertFalse(spurious_sphere(dict(label='golf ball',score=.9,mask=m)))
