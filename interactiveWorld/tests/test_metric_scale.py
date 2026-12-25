"""Synthetic check of the V20 standard-size scale rule (no photos, no per-scene values)."""
import numpy as np,cv2
from compiler.metric_scale import known_size_scale,scaled_camera,sphere_radius
from compiler.structured_dominos import project


def camera(height):
    pitch=np.deg2rad(28);fwd=np.array([0,np.cos(pitch),-np.sin(pitch)]);right=np.array([1.,0,0]);down=np.cross(fwd,right)
    return dict(position=[0,-height/np.tan(pitch),height],right=right.tolist(),down=down.tolist(),forward=fwd.tolist(),focal_px=900.,image_size=[960,640])


def sphere_mask(cam,center,r,shape=(640,960)):
    # silhouette of a sphere: sample its surface and fill the projected hull
    u,v=np.meshgrid(np.linspace(0,np.pi,40),np.linspace(0,2*np.pi,80));pts=np.c_[(np.sin(u)*np.cos(v)).ravel(),(np.sin(u)*np.sin(v)).ravel(),np.cos(u).ravel()]*r+center
    uv=project(pts,cam);m=np.zeros(shape,'uint8');cv2.fillConvexPoly(m,cv2.convexHull(np.rint(uv).astype('int32')),1);return m.astype(bool)


def obs(label,mask,score):
    ys,xs=np.nonzero(mask);return dict(label=label,role='sphere',mask=mask,score=score,box=[xs.min(),ys.min(),xs.max(),ys.max()])


def test_golf_scale_recovered():
    true=camera(.40);R=.0427/2
    balls=[obs('golf ball',sphere_mask(true,np.array([x,y,R]),R),.96) for x,y in [(-.05,.05),(.04,.12)]]
    wrong=scaled_camera(true,2.6)  # nominal prior made the scene 2.6x too large
    assert abs(2*sphere_radius(balls[0]['mask'],wrong)-2.6*.0427)<.006
    s,rec=known_size_scale(balls,[dict(b) for b in balls],wrong)
    assert rec['status'].startswith('applied') and abs(s*2.6-1)<.05,rec
    fixed=scaled_camera(wrong,s)
    assert abs(2*sphere_radius(balls[0]['mask'],fixed)-.0427)<.003


def test_more_confident_specific_name_wins():
    cam=camera(.5);m=sphere_mask(cam,np.array([0,.1,.07]),.07)
    raw=[obs('tennis ball',m,.5),obs('melon',m,.93),obs('ball',m,.47)]
    s,rec=known_size_scale(raw,[raw[1]],cam)
    assert s==1. and rec['votes']==0 if 'votes' in rec else s==1.


def test_generic_ball_does_not_veto():
    cam=camera(.5);m=sphere_mask(cam,np.array([0,.1,.03]),.03)
    raw=[obs('golf ball',m,.90),obs('ball',m,.97)]
    s,rec=known_size_scale(raw,[raw[1]],cam)
    assert rec.get('votes')==1


def test_no_prior_keeps_camera():
    cam=camera(.5);m=sphere_mask(cam,np.array([0,.1,.05]),.05)
    s,rec=known_size_scale([obs('ball',m,.9)],[obs('ball',m,.9)],cam)
    assert s==1. and rec['status'].startswith('no standard-size')


def test_conflicting_standard_sizes_are_ambiguous():
    cam=camera(.5);m=sphere_mask(cam,np.array([0,.1,.05]),.05)
    raw=[obs('tennis ball',m,.96),obs('softball',m,.93),obs('ball',m,.95)]
    s,rec=known_size_scale(raw,[raw[0]],cam)
    assert s==1. and rec['status'].startswith('standard-size category ambiguous')
