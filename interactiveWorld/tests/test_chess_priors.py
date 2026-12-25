import unittest,tempfile,hashlib
from pathlib import Path
from compiler.chess_priors import complete_piece,PROFILES
class ChessPriorsTests(unittest.TestCase):
 def test_mask_binding_and_mass_center(self):
  with tempfile.TemporaryDirectory() as root:
   Path(root,'mask').write_bytes(b'mask');o=dict(id='not_a_scene_id',shape='lathe',source_mask='mask',position=[.1,.2,.03],color_rgb=[2,3,4],size=[.02,.02,.06])
   for typ in PROFILES:
    p=dict(mask_sha256=hashlib.sha256(b'mask').hexdigest(),prediction=dict(piece_type=typ,head_visible='yes'))
    r=complete_piece(o,p,root);self.assertEqual(r['position'],o['position']);self.assertEqual(r['color_rgb'],o['color_rgb']);self.assertGreater(r['mass'],0);self.assertLess(abs(r['center_of_mass_local'][2]),.03);self.assertGreater(len(r['collision_parts']),3)
   p['mask_sha256']='incorrect'
   with self.assertRaises(ValueError):complete_piece(o,p,root)
 def test_hidden_head_not_invented(self):
  with tempfile.TemporaryDirectory() as root:
   Path(root,'mask').write_bytes(b'm');o=dict(source_mask='mask',profile=[[.01,0],[.01,.05]])
   p=dict(mask_sha256=hashlib.sha256(b'm').hexdigest(),prediction=dict(piece_type='king',head_visible='no'))
   self.assertEqual(complete_piece(o,p,root)['profile'],o['profile'])
if __name__=='__main__':unittest.main()
