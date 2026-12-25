import unittest,numpy as np
from compiler.mass_properties import lathe_mass_properties
class MassPropertiesTests(unittest.TestCase):
 def test_cylinder_matches_analytic(self):
  for R,H,m in [(.01,.06,.008),(.1,.3,2.),(1.,2.,30.)]:
   p=lathe_mass_properties([[R,-H/2],[R,H/2]],m);np.testing.assert_allclose(p['inertia_diagonal'],[m*(3*R*R+H*H)/12]*2+[m*R*R/2],rtol=1e-12);self.assertAlmostEqual(p['center_of_mass_local'][2],0)
 def test_cone_and_translation_scale(self):
  R,H,m=.02,.08,.025;p=lathe_mass_properties([[R,0],[0,H]],m);self.assertAlmostEqual(p['center_of_mass_local'][2],H/4);np.testing.assert_allclose(p['inertia_diagonal'],[m*(3*R*R/20+3*H*H/80)]*2+[3*m*R*R/10],rtol=1e-12)
  q=lathe_mass_properties([[R,3],[0,H+3]],m);np.testing.assert_allclose(q['inertia_diagonal'],p['inertia_diagonal'],rtol=1e-10)
  q=lathe_mass_properties([[2*R,0],[0,2*H]],m);np.testing.assert_allclose(q['inertia_diagonal'],np.array(p['inertia_diagonal'])*4,rtol=1e-12)
 def test_invalid_shape_rejected(self):
  for profile,m in [([[1,1],[1,0]],1),([[0,0],[0,1]],1),([[1,0],[1,1]],0)]:
   with self.assertRaises(ValueError):lathe_mass_properties(profile,m)
