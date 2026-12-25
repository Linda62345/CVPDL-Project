import copy,unittest
import numpy as np
from compiler.dynamic_assemblies import enable_compound_arch

class DynamicAssemblyTests(unittest.TestCase):
 def sample(self):
  return dict(objects=[],static_visuals=[dict(id='arch_left',position=[-.05,1,.05],size=[.02,.02,.1],quaternion=[0,0,0,1],collision=True),dict(id='arch_right',position=[.05,1,.05],size=[.02,.02,.1],quaternion=[0,0,0,1],collision=True),dict(id='arch_cap',position=[0,1,.11],size=[.12,.02,.02],quaternion=[0,0,0,1],collision=True)],arch_fit={})
 def test_input_and_hole_geometry_preserved(self):
  w=self.sample();original=copy.deepcopy(w);r=enable_compound_arch(w);self.assertEqual(w,original);self.assertEqual(r['static_visuals'],[]);a=r['objects'][-1];self.assertEqual(a['shape'],'compound');self.assertEqual(len(a['parts']),3)
  for source,p in zip(w['static_visuals'],a['parts']):np.testing.assert_allclose(np.array(p['position'])+a['position'],source['position']);self.assertEqual(p['size'],source['size'])
 def test_mass_and_center_are_volume_weighted(self):
  w=self.sample();a=enable_compound_arch(w,500)['objects'][-1];v=np.array([np.prod(p['size']) for p in w['static_visuals']]);self.assertAlmostEqual(a['mass'],float(v.sum()*500));np.testing.assert_allclose(a['position'],np.average([p['position'] for p in w['static_visuals']],axis=0,weights=v))
 def test_no_structure_is_noop_and_invalid_density_rejected(self):
  self.assertEqual(enable_compound_arch(dict(objects=[],static_visuals=[])),dict(objects=[],static_visuals=[]))
  with self.assertRaises(ValueError):enable_compound_arch(self.sample(),-1)
if __name__=='__main__':unittest.main()
