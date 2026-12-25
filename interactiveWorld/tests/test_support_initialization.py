import unittest
from compiler.support_initialization import ground_on_supports

class SupportInitializationTests(unittest.TestCase):
    def world(self):
        return dict(floor_z=0,objects=[dict(id='new',shape='sphere',size=[.06]*3,radius=.03,mass=.1,position=[0,0,.03]),dict(id='other',shape='sphere',size=[.06]*3,radius=.03,mass=.1,position=[2,0,.03])],surfaces=[dict(id='surface',top_z=.012,boundary_world=[[-.1,-.1,.012],[.1,-.1,.012],[.1,.1,.012],[-.1,.1,.012]])],joints=[])
    def test_raised_support_clearance_and_separate_ground_object(self):
        w=self.world();r=ground_on_supports(w);self.assertAlmostEqual(r['objects'][0]['position'][2],.042);self.assertEqual(r['objects'][1],w['objects'][1]);self.assertEqual(w['objects'][0]['position'][2],.03)
    def test_does_not_lift_hanging_or_fixed_bodies(self):
        w=self.world();w['joints']=[dict(type='pendulum',object='new')];w['objects'][1]['mass']=0;self.assertEqual(ground_on_supports(w)['objects'],w['objects'])
    def test_initialization_is_idempotent(self):
        a=ground_on_supports(self.world());b=ground_on_supports(a);self.assertEqual(a['objects'],b['objects']);self.assertEqual(b['support_initialization']['changes'],[])
