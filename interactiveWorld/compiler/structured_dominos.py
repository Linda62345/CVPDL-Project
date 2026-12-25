"""Photo-conditioned repeated-rigid fitting and static arch assembly.

Class templates are permitted; photo coordinates, counts and camera poses are
never read from an assisted reference. Hidden faces and static arch depth remain
explicit priors. This is a bounded-domain initializer, not arbitrary scene 3D.
"""
import hashlib
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from .automatic_scene import deduplicate_instances
from .scene_constraints import project_layout
from .instance_relations import resolve_instance_relations


def project(points,camera):
    b=np.array([camera[k] for k in ['right','down','forward']]);q=(np.asarray(points)-camera['position'])@b.T
    return q[...,:2]/np.maximum(q[...,2:],1e-8)*camera['focal_px']+np.array(camera['image_size'])/2


def rays(pixels,camera):
    uv=(np.asarray(pixels)-np.array(camera['image_size'])/2)/camera['focal_px']
    b=np.array([camera[k] for k in ['right','down','forward']]);return np.c_[uv,np.ones(len(uv))]@b


def ground(pixels,camera,height=0):
    d=rays(pixels,camera);eye=np.array(camera['position']);t=(height-eye[2])/d[:,2]
    if np.any(t<=0):raise ValueError('Estimated support intersection lies behind camera')
    return eye+d*t[:,None]


def make_camera(theta,ratio,H,f,w,h):
    return dict(position=[0,0,ratio*H],right=[1,0,0],down=[0,-float(np.sin(theta)),-float(np.cos(theta))],forward=[0,float(np.cos(theta)),-float(np.sin(theta))],focal_px=float(f),image_size=[w,h],target=[0,1,0],estimation='Shared upright-height and projected cuboid fit; nominal metric scale prior')


def detect_arch(observations,structures=None,allow_fallback=False):
    boxes=[o for o in observations if o['kind']=='box' and o['label'] in ['domino','wooden block']]
    if len(boxes)<5:return None
    if structures:
        candidates=[]
        for proposal in structures:
            mask=proposal['mask'];yy,xx=np.nonzero(mask)
            if len(xx)<150:continue
            low=yy>=np.percentile(yy,80);xs=np.unique(xx[low]);gaps=np.diff(xs)
            if not len(gaps):continue
            j=int(np.argmax(gaps));a,b=int(xs[j]),int(xs[j+1]);width=float(np.median([o['box'][2]-o['box'][0] for o in boxes]))
            if b-a<width*.7:continue
            feet=[]
            for side in [xx<(a+b)/2,xx>(a+b)/2]:
                sy,sx=yy[side],xx[side];bottom=sy>=np.percentile(sy,95);feet.append([float(np.median(sx[bottom])),float(np.percentile(sy,98))])
            members=[];ids=set()
            for o in boxes:
                clipped=o['mask']&mask
                if clipped.sum()/max(o['mask'].sum(),1)>.5:
                    ids.add(id(o));ys,xs2=np.nonzero(clipped);members.append(dict(o,mask=clipped,box=[int(xs2.min()),int(ys.min()),int(xs2.max()+1),int(ys.max()+1)]))
            if len(members)<5:continue
            candidates.append(dict(score=proposal['score'],feet=feet,opening=[a,int(yy.min()),b,int(np.median(yy[low]))],members=members,member_source_ids=ids,semantic_label=proposal.get('label'),semantic_mask=mask))
        if candidates:return max(candidates,key=lambda x:x['score'])
    if not allow_fallback:return None
    masks=np.array([o['mask'] for o in boxes]);union=np.any(masks,axis=0);width=float(np.median([o['box'][2]-o['box'][0] for o in boxes]));kernel=max(3,int(width*.12)|1)
    n,labels,stats,_=cv2.connectedComponentsWithStats(cv2.dilate(union.astype('uint8'),np.ones((kernel,kernel),'uint8')))
    best=None
    for label in range(1,n):
        x,y,W,H,area=stats[label]
        if W<width*2 or H<width*2 or area<300:continue
        component=union&(labels==label)
        for row in range(y+int(H*.35),y+H):
            xs=np.flatnonzero(component[row]);
            if len(xs)<4:continue
            jumps=np.flatnonzero(np.diff(xs)>width*.75)
            for j in jumps:
                a,b=int(xs[j]),int(xs[j+1]);mid=(a+b)//2
                below=component[row:y+H, max(0,mid-2):mid+3]
                above=np.flatnonzero(component[y:row,max(0,mid-2):mid+3].any(1))
                if below.mean()>.08 or not len(above):continue
                top=y+int(above.min());opening_height=row-top
                if opening_height<(b-a)*.55:continue
                upper=component[top:top+max(2,int(opening_height*.4)),a:b+1]
                if not len(upper) or upper.sum(1).max()/max(b-a,1)<.35:continue
                # Both sides must reach toward the crown. A long neighboring
                # domino chain cannot impersonate the far pillar of an arch.
                reaches=[]
                for edge in [a,b]:
                    band=component[top:int(row-opening_height*.35),max(0,int(edge-width*.5)):int(edge+width*.5)+1]
                    reaches.append(bool(band.any()))
                if not all(reaches):continue
                foot=[]
                for lo,hi in [(int(a-width*.65),a+1),(b,int(b+width*.65))]:
                    yy,xx=np.nonzero(component[:,max(0,lo):min(component.shape[1],hi)])
                    if len(yy)<20:break
                    bottom=yy>=np.percentile(yy,94);foot.append([float(np.median(xx[bottom])+max(0,lo)),float(np.percentile(yy,96))])
                if len(foot)!=2 or abs(foot[0][1]-foot[1][1])>opening_height*.4:continue
                score=(b-a)*opening_height
                if best is None or score>best['score']:best=dict(score=score,feet=foot,opening=[a,top,b,row],component=component,width=width)
    if best is None:return None
    left,right=best['feet'];members=[]
    for o in boxes:
        yy,xx=np.nonzero(o['mask']);cx,cy=float(np.median(xx)),float(np.median(yy))
        if left[0]-best['width']<cx<right[0]+best['width'] and cy<max(left[1],right[1])+best['width']*.25 and (o['mask']&best['component']).sum()/max(o['mask'].sum(),1)>.6:members.append(o)
    if len(members)<5:return None
    best['members']=members;return best


def mask_features(o):
    yy,xx=np.nonzero(o['mask']);bottom=yy>=np.percentile(yy,97)
    return np.array([np.median(xx[bottom]),np.median(yy[bottom])]),float(np.median(yy[yy<=np.percentile(yy,3)]))


SIGNS=np.array([[x,y,z] for x in [-1,1] for y in [-1,1] for z in [-1,1]])


def infer_chains(points,H,ball_pixels=None,feet_pixels=None):
    """Order repeated pieces from proximity and continuity, leaving large gaps.

    Ordering changes orientations only. It never closes a gap or invents a piece.
    """
    N=len(points);remaining=set(range(N));chains=[]
    if ball_pixels and feet_pixels is not None:
        distances=np.linalg.norm(np.asarray(feet_pixels)[:,None]-np.asarray(ball_pixels)[None],axis=2).min(1)
    else:distances=np.arange(N)
    while remaining:
        start=min(remaining,key=lambda i:distances[i]);chain=[start];remaining.remove(start)
        while remaining:
            last=chain[-1];choices=[]
            for j in remaining:
                d=points[j,:2]-points[last,:2];length=np.linalg.norm(d)
                if length>H*1.35:continue
                turn=0.
                if len(chain)>1:
                    prev=points[last,:2]-points[chain[-2],:2];turn=1-(prev@d)/max(np.linalg.norm(prev)*length,1e-9)
                choices.append((length+H*.25*turn,j))
            if not choices:break
            j=min(choices)[1];chain.append(j);remaining.remove(j)
        chains.append(chain)
    yaw=np.zeros(N)
    for chain in chains:
        for k,i in enumerate(chain):
            if len(chain)==1:continue
            a=points[chain[max(0,k-1)],:2];b=points[chain[min(len(chain)-1,k+1)],:2];d=b-a;yaw[i]=np.arctan2(d[1],d[0])-np.pi/2
    return chains,yaw


def box_vertices(position,size,yaw=0,quaternion=None):
    R=Rotation.from_quat(quaternion).as_matrix() if quaternion is not None else Rotation.from_euler('z',yaw).as_matrix()
    return (SIGNS*np.array(size)/2)@R.T+position


def fit_camera_and_poses(observations,w,h,prior,ball_pixels=None):
    H=prior.get('nominal_height_m',.066);f=w*prior.get('focal_ratio_prior',1.2)
    feet=np.array([mask_features(o)[0] for o in observations]);tops=np.array([mask_features(o)[1] for o in observations]);bbox=np.array([o['box'] for o in observations]);pixel_height=bbox[:,3]-bbox[:,1]
    occluded=np.array([o.get('amodal_completion',False) for o in observations])
    full=(pixel_height/np.maximum(bbox[:,2]-bbox[:,0],1)>1.6)&(pixel_height>15)&~occluded
    if full.sum()<5:raise ValueError('Insufficient repeated upright observations for camera fit')
    def upright_residual(p):
        th,ratio=p;B=feet[full,1]-h/2;z=ratio*f/(B*np.cos(th)+f*np.sin(th));T=(B*z-f*np.cos(th))/(z-np.sin(th));return T+h/2-tops[full]
    init=least_squares(upright_residual,[.35,6],bounds=([.07,2],[.95,25]),loss='soft_l1',f_scale=3)
    top_pixels=np.array([[float(np.median(np.nonzero(o['mask'])[1][np.nonzero(o['mask'])[0]<=np.percentile(np.nonzero(o['mask'])[0],3)])),t] for o,t in zip(observations,tops)])
    def positions_for(camera):
        p=ground(feet,camera)
        if occluded.any():p[occluded]=ground(top_pixels[occluded],camera,H)
        p[:,2]=H/2;return p
    cam=make_camera(*init.x,H,f,w,h);p=positions_for(cam)
    chains,initial_yaw=infer_chains(p,H,ball_pixels,feet)
    size=np.array([H*prior['width_to_height'],H*prior['thickness_to_height'],H]);N=len(observations)
    def parameters(x):
        camera=make_camera(x[0],x[1],H,x[2],w,h);positions=positions_for(camera);return camera,positions,x[3:]
    def residual(x):
        camera,positions,yaw=parameters(x);c,s=np.cos(yaw),np.sin(yaw);v=SIGNS[None,:,:]*size/2;X=v[:,:,0]*c[:,None]-v[:,:,1]*s[:,None];Y=v[:,:,0]*s[:,None]+v[:,:,1]*c[:,None];Z=np.broadcast_to(v[:,:,2],(N,8));vertices=np.stack([X,Y,Z],-1)+positions[:,None,:]
        uv=project(vertices,camera);pred=np.c_[uv.min(1),uv.max(1)];r=(pred-bbox)/np.maximum(pixel_height,np.median(pixel_height[full])*.7)[:,None]
        # An occlusion boundary is not the object's base. The full box may extend
        # below the visible mask, but must cover all observed pixels.
        r[occluded,3]=np.minimum(r[occluded,3],0)
        r[:,[0,2]]*=.45;r[~full]*=.3
        return np.r_[r.ravel(),.12*np.sin(2*(yaw-initial_yaw)),.02*(x[:2]-init.x),.8*(x[2]/f-1)]
    x=np.r_[init.x,f,initial_yaw];fit=least_squares(residual,x,bounds=(np.r_[.07,2,w*.65,initial_yaw-np.pi*.24],np.r_[.95,25,w*2,initial_yaw+np.pi*.24]),loss='soft_l1',f_scale=.06,max_nfev=150,x_scale='jac')
    camera,positions,yaw=parameters(fit.x)
    return camera,positions,yaw,size,dict(pitch_degrees=float(np.degrees(fit.x[0])),camera_height_over_domino_height=float(fit.x[1]),fitted_focal_px=float(fit.x[2]),upright_fit_median_px=float(np.median(abs(upright_residual(init.x)))),normalized_residual_median=float(np.median(abs(residual(fit.x)))),observations=N,complete_observations=int(full.sum()),occluded_completions=int(occluded.sum()),chains=chains,success=bool(fit.success),focal_prior_px=f,absolute_scale='Nominal class height, not measured metric scale')


def rectified_face(rgb,obj,camera,mask,root,identifier):
    size=np.array(obj['size']);q=obj.get('quaternion');R=Rotation.from_quat(q).as_matrix() if q else Rotation.from_euler('z',obj.get('yaw',0)).as_matrix()
    eye=np.array(camera['position'])-obj['position'];side=1 if eye@R[:,1]>0 else -1
    corners=np.array([[-1,side,1],[1,side,1],[1,side,-1],[-1,side,-1]])*size/2
    quad=project(corners@R.T+obj['position'],camera).astype('float32')
    visible=rgb[mask];color=np.median(visible,axis=0).astype('uint8');clean=rgb.copy();clean[~cv2.dilate(mask.astype('uint8'),np.ones((3,3),'uint8')).astype(bool)]=color
    M=cv2.getPerspectiveTransform(quad,np.float32([[0,0],[127,0],[127,319],[0,319]]));face=cv2.warpPerspective(clean,M,(128,320),borderMode=cv2.BORDER_CONSTANT,borderValue=tuple(int(x) for x in color))
    # Dataset control overlays are not material. Only small saturated green
    # contamination is inpainted for the neutral domino class.
    hsv=cv2.cvtColor(face,cv2.COLOR_RGB2HSV);overlay=((hsv[:,:,0]>35)&(hsv[:,:,0]<95)&(hsv[:,:,1]>130)&(hsv[:,:,2]>100)).astype('uint8')*255
    if 0<np.mean(overlay>0)<.2:face=cv2.inpaint(face,overlay,3,cv2.INPAINT_TELEA)
    path=f'assets/{identifier}_face.png';Image.fromarray(face).save(root/path)
    return path,color.tolist(),quad.tolist()


def assemble_arch(arch,camera,thickness,rgb,root):
    if arch is None:return [],dict(status='NOT_DETECTED')
    feet=ground(arch['feet'],camera);X=feet[1]-feet[0];X[2]=0;X/=np.linalg.norm(X);Z=np.array([0.,0,1.]);Y=np.cross(Z,X);center=feet.mean(0);eye=np.array(camera['position']);objects=[]
    for i,o in enumerate(arch['members']):
        yy,xx=np.nonzero(o['mask']);take=np.arange(0,len(xx),max(1,len(xx)//3000));d=rays(np.c_[xx[take],yy[take]],camera);den=d@Y
        if np.any(abs(den)<1e-5):continue
        t=((center-eye)@Y)/den;points=eye+d*t[:,None];plane=np.c_[(points-center)@X,points[:,2]]
        rect=cv2.minAreaRect(np.ascontiguousarray(plane,dtype='float32'));(u,z),(W,H),angle=rect
        if min(W,H)<.001 or z+H/2<-.01:continue
        phi=np.radians(angle);axisX=np.cos(phi)*X+np.sin(phi)*Z;axisZ=-np.sin(phi)*X+np.cos(phi)*Z;R=np.stack([axisX,Y,axisZ],1)
        obj=dict(id=f'arch_{i:02}',size=[float(W),float(thickness),float(H)],position=(center+X*u+Z*z).tolist(),quaternion=Rotation.from_matrix(R).as_quat().tolist(),yaw=0,collision=True)
        path,color,quad=rectified_face(rgb,obj,camera,o['mask'],root,obj['id']);obj.update(source_crop=path,color_rgb=color,source_face_quad_px=quad,repeat_observed_back=True,provenance='Automatic connected arch group; vertical facade fit; inferred extrusion; fixed collision assembly')
        objects.append(obj)
    return objects,dict(status='BUILT_STATIC_APPROXIMATION',parts=len(objects),feet_px=arch['feet'],opening_px=arch['opening'],hidden_depth='Shared thickness prior',dynamic_collapse=False)


def build_structured(rgb,observations,root,prior,source_hash=None):
    root=Path(root)
    if (root/'world.json').exists():raise ValueError('Existing world must not be overwritten')
    (root/'assets').mkdir(parents=True,exist_ok=True)
    structures=[o for o in observations if o['kind']=='structure'];observations=[o for o in observations if o['kind']!='structure']
    observations,dup=deduplicate_instances(observations,.6);observations,parts=resolve_instance_relations(observations)
    arch=detect_arch(observations,structures);arch_ids=arch.get('member_source_ids',set(id(o) for o in arch['members'])) if arch else set()
    standing=[dict(o) for o in observations if o['kind']=='box' and o['label'] in ['domino','wooden block'] and id(o) not in arch_ids and (o['box'][3]-o['box'][1])/max(o['box'][2]-o['box'][0],1)>.4]
    for o in standing:
        ratio=(o['box'][3]-o['box'][1])/max(o['box'][2]-o['box'][0],1)
        o['amodal_completion']=ratio<=1.35
    ball_pixels=[[(o['box'][0]+o['box'][2])/2,(o['box'][1]+o['box'][3])/2] for o in observations if o['kind']=='sphere']
    # V21: too few upright tiles to fit a camera (e.g. flat or grouped tiles): let the caller use the general route.
    if len(standing)<3:raise ValueError(f'only {len(standing)} upright tiles; structured fit needs at least 3')
    h,w=rgb.shape[:2];camera,positions,yaws,size,fit=fit_camera_and_poses(standing,w,h,prior,ball_pixels)
    if prior.get('joint_structure',True):
        # Compare visible heights against the shared projected shape, rather than a
        # fixed aspect-ratio cutoff. Short masks are not automatically short objects.
        new_occlusions=[]
        for i,(o,pos,yaw) in enumerate(zip(standing,positions,yaws)):
            uv=project(box_vertices(pos,size,yaw),camera);expected=uv[:,1].max()-uv[:,1].min();visible=o['box'][3]-o['box'][1]
            if visible<expected*.86 and not o.get('amodal_completion',False):
                o['amodal_completion']=True;new_occlusions.append(i)
        if new_occlusions:
            camera,positions,yaws,size,fit=fit_camera_and_poses(standing,w,h,prior,ball_pixels)
        fit['shared_height_occlusion_updates']=new_occlusions
        from .joint_structure import refine_chain,remove_repeated_parts
        keep,repeated_rejections=remove_repeated_parts(standing,positions,size)
        standing=[standing[i] for i in keep];positions=positions[keep];yaws=yaws[keep]
        fit['repeated_part_rejections']=repeated_rejections
        camera,positions,yaws,size,joint=refine_chain(standing,camera,positions,yaws,size,ball_pixels);fit['joint_refinement']=joint
    objects=[]
    for o in observations:
        if o['kind']!='sphere':continue
        cs,_=cv2.findContours(o['mask'].astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if not cs:continue
        (u,v),rp=cv2.minEnclosingCircle(max(cs,key=cv2.contourArea));d=rays([[u,v]],camera)[0];k=rp/camera['focal_px'];t=camera['position'][2]/(k-d[2]);radius=float(k*t)
        if t<=0:continue
        position=(np.array(camera['position'])+d*t).tolist();identifier=f'object_{len(objects):02}';mask_path=f'assets/{identifier}_mask.png';Image.fromarray(o['mask'].astype('uint8')*255).save(root/mask_path);color=np.median(rgb[o['mask']],axis=0).astype(int).tolist()
        objects.append(dict(id=identifier,label='ball',shape='sphere',position=position,radius=radius,size=[radius*2]*3,yaw=0,mass=float(1700*4/3*np.pi*radius**3),source_mask=mask_path,source_box_px=o['box'],color_rgb=color))
    for o,p,yaw in zip(standing,positions,yaws):
        identifier=f'object_{len(objects):02}';obj=dict(id=identifier,label='domino',shape='box',position=p.tolist(),size=size.tolist(),yaw=float(yaw),mass=float(550*np.prod(size)),source_box_px=o['box'],repeat_observed_back=True,amodal_completion=o.get('amodal_completion',False))
        path,color,quad=rectified_face(rgb,obj,camera,o['mask'],root,identifier);mask_path=f'assets/{identifier}_mask.png';Image.fromarray(o['mask'].astype('uint8')*255).save(root/mask_path);obj.update(source_crop=path,source_mask=mask_path,color_rgb=color,source_face_quad_px=quad)
        objects.append(obj)
    # Contact correction is bounded by observations; reject excessive changes.
    original=[o['position'][:] for o in objects]
    extent=np.array(original)[:,:2];lo=extent.min(0)-size[2]*3;hi=extent.max(0)+size[2]*3
    boundary=[[lo[0],lo[1],0],[hi[0],lo[1],0],[hi[0],hi[1],0],[lo[0],hi[1],0]]
    corrected=project_layout(dict(objects=objects,surfaces=[dict(boundary_world=boundary)]),clearance=.0002)
    contact=corrected['layout_constraints'];contact['method']='Oriented footprint separating-axis projection with observation displacement guard'
    if contact['max_position_correction_m']>size[2]*.25:
        contact.update(applied=False,reason='Excessive correction; retained observation fit for review')
    else:
        objects=corrected['objects'];contact['applied']=True
    for obj,o in zip(objects[-len(standing):],standing):
        path,color,quad=rectified_face(rgb,obj,camera,o['mask'],root,obj['id']);obj.update(source_crop=path,color_rgb=color,source_face_quad_px=quad)
    if prior.get('joint_structure',True):
        from .joint_structure import choose_arch
        static,arch_report=choose_arch(arch,camera,size,rgb,root,assemble_arch)
    else:static,arch_report=assemble_arch(arch,camera,size[1],rgb,root)
    Image.fromarray(rgb).save(root/'assets/original.jpg',quality=95)
    audit=rgb.copy()
    for obj in objects:
        if obj.get('source_face_quad_px'):
            cv2.polylines(audit,[np.rint(obj['source_face_quad_px']).astype('int32')],True,(255,215,0),1)
    if arch is not None:
        contours,_=cv2.findContours(arch.get('semantic_mask',arch.get('component')).astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);cv2.drawContours(audit,contours,-1,(0,220,255),2)
    Image.fromarray(audit).save(root/'assets/geometry_audit.jpg',quality=95)
    dynamic_union=np.any([o['mask'] for o in observations if o['kind']!='support'],axis=0);support=[o['mask'] for o in observations if o['kind']=='support'];mask=(max(support,key=np.sum) if support else np.ones((h,w),bool))&~cv2.dilate(dynamic_union.astype('uint8'),np.ones((9,9),'uint8')).astype(bool)
    color=np.median(rgb[mask],axis=0).astype(int).tolist() if mask.sum()>100 else [80,125,110]
    world=dict(schema='viewforce.automatic_rigid.v1',source_image='assets/original.jpg',source_sha256=source_hash,objects=objects,static_visuals=static,camera=camera,support=dict(color_rgb=color,plane_z=0),automation=dict(manual_positions=False,manual_masks=False,per_image_constants=False,class_template=True),status='STRUCTURED_AUTOMATIC_REQUIRES_REVIEW',accepted_instances_image='assets/geometry_audit.jpg',camera_fit=fit,arch_fit=arch_report,contact_diagnostics=contact,instance_rejections=dup+parts,shape_prior=prior,method='Shared camera and repeated dimensions, automatic feet/chain orientation, geometric face rectification, static arch facade assembly',limits=['Single-image geometry is ambiguous; class/scale/depth priors used','Hidden faces repeat observed texture, not recovered truth','Arch is fixed and approximate, not a dynamic collapse simulation','Not arbitrary-scene or real-physics reconstruction'])
    if prior.get('joint_structure',True):world['method']='Automatic mask hypotheses, shared-height occlusion inference, joint camera/XY/yaw outline/contact fit, MST chain paths and supported arch-family selection'
    if prior.get('dynamic_arch',True):
        from .dynamic_assemblies import enable_compound_arch
        world=enable_compound_arch(world)
    (root/'world.json').write_text(json.dumps(world,indent=2,default=lambda v:v.item() if isinstance(v,np.generic) else v.tolist()));return world
