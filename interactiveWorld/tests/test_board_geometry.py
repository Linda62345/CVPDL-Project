import unittest
import cv2,numpy as np
from compiler.board_geometry import fit_square_support
from compiler.instance_relations import merge_tiny_upright_fragments
class BoardGeometryTests(unittest.TestCase):
 def test_completed_square_has_valid_camera_and_covers_observation(self):
  mask=np.zeros((240,320),np.uint8);cv2.fillConvexPoly(mask,np.array([[45,180],[110,115],[265,145],[230,205]]),1)
  camera,q,report=fit_square_support(mask.astype(bool),[320,240],[[90,160],[200,165]])
  self.assertGreater(camera['position'][2],0);R=np.array([camera[k] for k in ['right','down','forward']]);np.testing.assert_allclose(R@R.T,np.eye(3),atol=1e-6);self.assertTrue(cv2.isContourConvex(q.astype('float32')));self.assertLess(report['selected']['mask_outside_rms_px'],3);self.assertFalse(report['metric_scale_observed'])
 def test_empty_support_fails(self):
  with self.assertRaises(ValueError):fit_square_support(np.zeros((40,40),bool),[40,40])
 def test_touching_head_merges_but_separate_small_piece_does_not(self):
  rgb=np.full((100,100,3),60,np.uint8)
  def obj(box):
   x,y,X,Y=box;m=np.zeros((100,100),bool);m[y:Y,x:X]=True;return dict(label='chess piece',role='lathe',mask=m,box=box)
  obs=[obj([20,20,40,80]),obj([25,14,34,20]),obj([65,20,85,80]),obj([50,10,56,16])]
  original=obs[0]['mask'].copy();kept,records=merge_tiny_upright_fragments(rgb,obs)
  self.assertEqual(len(kept),3);self.assertEqual(len(records),1);np.testing.assert_array_equal(obs[0]['mask'],original)
if __name__=='__main__':unittest.main()
