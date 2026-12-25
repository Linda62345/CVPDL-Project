import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from compiler.automatic_scene import compile_world,deduplicate_instances,refine_contacts
from compiler.instance_relations import resolve_instance_relations


class AutomaticSceneTests(unittest.TestCase):
    def test_rejected_board_cannot_swallow_all_pieces(self):
        board=np.ones((80,100),bool);piece=np.zeros_like(board);piece[15:55,45:70]=True
        obs=[dict(kind='support',label='chessboard',score=.9,mask=board),dict(kind='box',label='wooden block',score=.8,mask=board),dict(kind='box',label='chess piece',score=.9,mask=piece)]
        kept,rejected=resolve_instance_relations(obs)
        self.assertEqual(len(kept),2);self.assertTrue(any(o is obs[2] for o in kept));self.assertEqual(len(rejected),1)

    def test_visible_part_and_support_conflicts_do_not_become_bodies(self):
        mask=np.zeros((80,100),bool);mask[10:55,10:40]=True
        head=np.zeros_like(mask);head[10:25,18:32]=True
        neighbor=np.zeros_like(mask);neighbor[15:55,45:70]=True
        board=np.zeros_like(mask);board[58:78,5:95]=True
        obs=[dict(kind='box',label='chess piece',score=.9,mask=mask),dict(kind='sphere',label='ball',score=.95,mask=head),dict(kind='box',label='chess piece',score=.8,mask=neighbor),dict(kind='support',label='chessboard',score=.9,mask=board),dict(kind='box',label='wooden block',score=.5,mask=board)]
        kept,rejected=resolve_instance_relations(obs)
        self.assertEqual(len(kept),3);self.assertEqual(len(rejected),2)
        self.assertTrue(any(o is obs[2] for o in kept))

    def fixtures(self):
        h,w=120,180;yy,xx=np.indices((h,w));depth=1+yy*.012
        rgb=np.full((h,w,3),[80,130,110],np.uint8);observations=[]
        for i,(u,v,r) in enumerate([(55,84,9),(125,76,11)]):
            mask=(xx-u)**2+(yy-v)**2<=r*r;rgb[mask]=[200,70+i*80,40]
            observations.append(dict(label='ball',kind='sphere',score=.8,box=[u-r,v-r,u+r+1,v+r+1],mask=mask))
        observations.append(dict(label='table',kind='support',score=.9,box=[0,0,w,h],mask=np.ones((h,w),bool)))
        return rgb,depth,observations

    def test_filename_independent_scene_and_projection_constraints(self):
        rgb,depth,obs=self.fixtures()
        with tempfile.TemporaryDirectory() as temp:
            worlds=[]
            for name in ['unseen_8c2','anything_else']:
                out=Path(temp)/name;(out/'assets').mkdir(parents=True);worlds.append(compile_world(rgb,depth,obs,out))
            self.assertEqual(worlds[0]['objects'],worlds[1]['objects'])
            self.assertFalse(worlds[0]['automation']['manual_positions'])
            cam=worlds[0]['camera'];eye=np.array(cam['position'])
            for o in worlds[0]['objects']:
                q=np.array(o['position'])-eye;z=q@cam['forward'];u=cam['focal_px']*(q@cam['right'])/z+rgb.shape[1]/2;v=cam['focal_px']*(q@cam['down'])/z+rgb.shape[0]/2
                x1,y1,x2,y2=o['source_box_px'];self.assertAlmostEqual(u,(x1+x2-1)/2,places=4);self.assertAlmostEqual(v,(y1+y2-1)/2,places=4)
                self.assertAlmostEqual(o['position'][2],o['radius'],places=8)
                expected=(x2-x1-1)/2;self.assertAlmostEqual(cam['focal_px']*o['radius']/z,expected,delta=.3)

    def test_same_instance_cannot_be_both_ball_and_box(self):
        _,_,obs=self.fixtures();duplicate=dict(obs[0],kind='box',label='cube',score=.75)
        kept,rejected=deduplicate_instances([obs[0],duplicate]);self.assertEqual(len(kept),1);self.assertEqual(kept[0]['kind'],'sphere');self.assertEqual(len(rejected),1)

    def test_contact_projection_records_its_modification(self):
        objects=[dict(shape='sphere',radius=.03,position=[x,0,.03],size=[.06]*3,yaw=0) for x in [0,.04]]
        report=refine_contacts(objects);self.assertEqual(report['overlap_pairs_before'],1);self.assertEqual(report['overlap_pairs_after'],0);self.assertGreater(report['max_position_correction_m'],0)
        self.assertGreaterEqual(np.linalg.norm(np.array(objects[0]['position'])-objects[1]['position']),.06)

    def test_no_detected_object_does_not_invent_one(self):
        rgb,depth,_=self.fixtures()
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):compile_world(rgb,depth,[],Path(temp))


if __name__=='__main__':unittest.main()
