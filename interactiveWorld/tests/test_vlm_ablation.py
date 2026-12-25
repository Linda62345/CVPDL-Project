import unittest,numpy as np
from compiler.vlm_ablation import isolate,selected_ids,triptych
class InputAblationTests(unittest.TestCase):
 def test_hard_isolation_does_not_leak_other_rgb(self):
  rgb=np.arange(6*8*3,dtype=np.uint8).reshape(6,8,3);mask=np.zeros((6,8),bool);mask[1:4,2:6]=True;o=isolate(rgb,mask);np.testing.assert_array_equal(o[mask],rgb[mask]);self.assertTrue((o[~mask]==127).all());self.assertFalse(np.shares_memory(o,rgb))
 def test_invalid_selection_rejected(self):
  with self.assertRaises(ValueError):isolate(np.zeros((3,4,3),np.uint8),np.zeros((3,4),bool))
  with self.assertRaises(ValueError):isolate(np.zeros((3,4,3),np.uint8),np.ones((4,4),bool))
 def test_sampling_preserves_stable_caller_ids(self):
  x=selected_ids(51);self.assertEqual(x,selected_ids(51));self.assertTrue(set(range(1,6))<=set(x));self.assertEqual(x,sorted(set(x)));self.assertTrue(all(1<=i<=51 for i in x));self.assertEqual(selected_ids(1),[1]);self.assertEqual(selected_ids(0),[])
 def test_triptych_handles_edge_mask(self):
  rgb=np.ones((40,60,3),np.uint8)*200;mask=np.zeros((40,60),bool);mask[:3,:4]=True;im=triptych(rgb,mask,7);self.assertEqual(im.size,(1440,460))
if __name__=='__main__':unittest.main()
