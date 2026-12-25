"""Retain automatically segmented board surfaces as finite, editable geometry."""
import cv2
import numpy as np
from PIL import Image


def build_surfaces(rgb,observations,world,root):
    h,w=rgb.shape[:2];camera=world['camera'];eye=np.array(camera['position']);basis=np.array([camera[k] for k in ['right','down','forward']]);surfaces=[];failures=[]
    for obs in observations:
        if obs['kind']!='support' or 'board' not in obs['label']:continue
        clean=obs['mask'].copy();x1,y1,x2,y2=map(int,obs['box']);clip=np.zeros_like(clean);clip[max(0,y1):min(h,y2+1),max(0,x1):min(w,x2+1)]=True;clean&=clip
        dynamic=[o for o in observations if o['kind']!='support'];typical=np.median([o['mask'].sum() for o in dynamic]) if dynamic else 0
        for o in dynamic:
            if o['mask'].sum()<typical*3.5:clean&=~cv2.dilate(o['mask'].astype('uint8'),np.ones((3,3),'uint8')).astype(bool)
        mask_path=f'assets/surface_{len(surfaces):02}_mask.png';Image.fromarray(clean.astype('uint8')*255).save(root/mask_path)
        cs,_=cv2.findContours(clean.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if not cs:continue
        hull=cv2.convexHull(max(cs,key=cv2.contourArea));perimeter=cv2.arcLength(hull,True);quad=None
        for eps in np.linspace(.005,.10,40):
            approx=cv2.approxPolyDP(hull,eps*perimeter,True)
            if len(approx)==4:quad=approx[:,0,:].astype(float);break
        if quad is None:failures.append(dict(label=obs['label'],reason='No stable quadrilateral support boundary'));continue
        center=quad.mean(0);quad=quad[np.argsort(np.arctan2(quad[:,1]-center[1],quad[:,0]-center[0]))]
        quad=np.roll(quad,-np.argmin(quad.sum(1)),axis=0);points=[]
        for u,v in quad:
            ray=np.array([(u-w/2)/camera['focal_px'],(v-h/2)/camera['focal_px'],1.])@basis
            t=-eye[2]/ray[2]
            if t<=0:break
            points.append((eye+t*ray).tolist())
        if len(points)!=4:failures.append(dict(label=obs['label'],reason='Board ray intersects behind camera'));continue
        points=np.array(points);span=np.ptp(points[:,:2],axis=0);thickness=float(np.clip(max(span)*.025,.008,.05))
        visible=obs['mask'].copy()
        for o in observations:
            if o['kind']!='support':visible&=~cv2.dilate(o['mask'].astype('uint8'),np.ones((3,3),'uint8')).astype(bool)
        pixels=rgb[visible]
        if len(pixels)<100:pixels=rgb[obs['mask']]
        brightness=pixels.mean(1);palette=[np.median(pixels[brightness<=np.percentile(brightness,30)],axis=0),np.median(pixels[brightness>=np.percentile(brightness,70)],axis=0)]
        # A chessboard's hidden cells use an explicit 8x8 structural prior.
        size=512;yy,xx=np.indices((size,size));checker=((xx//64+yy//64)%2).astype(bool);texture=np.empty((size,size,3),'uint8');texture[~checker]=palette[0];texture[checker]=palette[1]
        path=f'assets/surface_{len(surfaces):02}.png';Image.fromarray(texture).save(root/path)
        surfaces.append(dict(id=f'surface_{len(surfaces):02}',label=obs['label'],boundary_world=points.tolist(),source_corners_px=quad.tolist(),thickness=thickness,texture=path,
            side_color_rgb=np.median(pixels,axis=0).astype(int).tolist(),source_mask=mask_path,frame_inset_fraction=.04,static=True,top_z=0.,
            provenance='Automatic SAM2 board mask, convex quad fit, estimated camera projection; checker colors from unoccluded pixels; 8x8 hidden-cell prior',
            uncertainty=['Corners behind objects inferred by convex hull','Camera, physical dimensions and thickness not ground truth','Board pattern uses structural prior, not recovered hidden texture']))
    return surfaces,failures
