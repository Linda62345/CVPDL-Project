"""Shared native-resolution reconstruction from a photo, arrow and optional click prompts."""
import argparse
import csv
import ctypes
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.optimize import least_squares
import torch
from transformers import Sam3Model, Sam3Processor


def depth_prediction(photo, model, cfg, decode_pose):
    h,w=photo.shape[:2]
    limit=cfg['depth_long_side']
    sw,sh=[max(14,round(limit*v/max(w,h)/14)*14) for v in (w,h)]
    x=torch.from_numpy(cv2.resize(photo,(sw,sh),interpolation=cv2.INTER_AREA)).permute(2,0,1)[None].cuda().float()/255
    with torch.inference_mode(),torch.autocast('cuda',dtype=torch.bfloat16):
        result=model(x)
    _,intr=decode_pose(result['pose_enc'],(sh,sw))
    k=intr[0,0].float().cpu().numpy()
    k[0]*=w/sw
    k[1]*=h/sh
    z=result['depth'][0,0,...,0].float().cpu().numpy()
    return cv2.resize(z,(w,h)),k


def segment(photo, model, processor, clicks, cfg):
    items=[]
    prompts=list(cfg['prompts'].items())
    for i,(label,text) in enumerate(prompts):
        tokens=processor(images=photo,text=text,return_tensors='pt').to(model.device)
        with torch.inference_mode():
            pred=model(**tokens)
        found=processor.post_process_instance_segmentation(pred,threshold=cfg['confidence'],
            mask_threshold=cfg['mask_threshold'],target_sizes=tokens.original_sizes.tolist())[0]
        for mask,score in zip(found['masks'].cpu().numpy(),found['scores'].float().cpu().numpy()):
            items.append((label,float(score),mask.astype(bool)))
    w,h=photo.size
    p=round(min(w,h)*cfg['click_box_fraction'])
    for click in clicks:
        x,y=click['xy']
        box=[max(0,x-p),max(0,y-p),min(w-1,x+p),min(h-1,y+p)]
        tokens=processor(images=photo,input_boxes=[[box]],input_boxes_labels=[[1]],return_tensors='pt').to(model.device)
        with torch.inference_mode():
            pred=model(**tokens)
        found=processor.post_process_instance_segmentation(pred,threshold=cfg['confidence'],
            mask_threshold=cfg['mask_threshold'],target_sizes=tokens.original_sizes.tolist())[0]
        for mask,score in zip(found['masks'].cpu().numpy(),found['scores'].float().cpu().numpy()):
            if mask[int(y),int(x)]:
                items.append((click.get('label','ball'),float(score)+1,mask.astype(bool)))
                break
    keep=[]
    for label,score,mask in sorted(items,key=lambda x:-x[1]):
        if not mask.any():continue
        if any(other==label and (mask&pm).sum()/(mask|pm).sum()>cfg['nms_iou'] for other,_,pm in keep):
            continue
        keep.append((label,score,mask))
    return keep


def circle(mask,cfg):
    curves,_=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    q=max(curves,key=cv2.contourArea)[:,0].astype(float)
    x,y,w,h=cv2.boundingRect(q.astype(np.int32))
    H,W=mask.shape
    q=q[(q[:,0]>0)&(q[:,0]<W-1)&(q[:,1]>0)&(q[:,1]<H-1)]
    r=max(w,h)/2
    if len(q)<10 or r<cfg['min_ball_radius_px'] or r>min(mask.shape)*cfg['max_ball_radius_fraction']:
        return None
    guess=[x+w/2,y+h/2,r]
    def error(v):
        return np.linalg.norm(q-v[:2],axis=1)-v[2]
    fit=least_squares(error,guess,loss='soft_l1',f_scale=1.5,
        bounds=(np.array(guess)-[r*.8,r*.8,r*.55],np.array(guess)+[r*.8,r*.8,r*.6])).x
    return fit,q


def table_plane(rgb,depth,k,excluded,cfg):
    h,w=depth.shape
    hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)
    available=~excluded&np.isfinite(depth)&(depth>0)
    center=available[h//5:4*h//5,w//5:4*w//5]
    middle=hsv[h//5:4*h//5,w//5:4*w//5]
    vivid=center&(middle[...,1]>40)
    if vivid.sum()>.22*center.size:
        hue=int(np.bincount(middle[...,0][vivid],minlength=180).argmax())
        delta=abs(hsv[...,0].astype(int)-hue)
        felt=available&(np.minimum(delta,180-delta)<cfg['cloth_hue_tolerance'])&(hsv[...,1]>35)
    else:
        l=float(np.median(middle[...,2][center]))
        felt=available&(hsv[...,1]<65)&(abs(hsv[...,2].astype(float)-l)<44)
    rng=np.random.default_rng(cfg['seed'])
    q=np.argwhere(felt)
    if len(q)<100:raise ValueError('insufficient felt pixels')
    y,x=q[rng.choice(len(q),min(len(q),cfg['plane_samples']),replace=False)].T
    rays=np.c_[x,y,np.ones(len(x))]@np.linalg.inv(k).T
    p=rays*depth[y,x,None]
    best=np.zeros(len(p),bool)
    threshold=np.median(depth[y,x])*cfg['plane_tolerance']
    for _ in range(cfg['plane_trials']):
        a,b,c=p[rng.choice(len(p),3,replace=False)]
        n=np.cross(b-a,c-a)
        norm=np.linalg.norm(n)
        if norm<1e-10:continue
        hit=abs(np.einsum('ij,j->i',p-a,n/norm))<threshold
        if hit.sum()>best.sum():best=hit
    if best.sum()<3:raise ValueError('no table plane')
    pivot=p[best].mean(0)
    n=np.linalg.svd(p[best]-pivot,full_matrices=False)[2][-1]
    if n@pivot>0:n=-n
    return n,float(n@pivot),float(best.mean())


def photo_sprite(rgb,mask,fit,donor,cfg):
    h,w=mask.shape
    x,y,r=fit
    m=int(np.ceil(r))+3
    xx,yy=np.meshgrid(np.arange(max(0,int(x)-m),min(w,int(x)+m+1)),
                      np.arange(max(0,int(y)-m),min(h,int(y)+m+1)))
    local=rgb[yy,xx].copy()
    valid=mask[yy,xx]
    alpha=np.clip(r+.65-cfg.get('sprite_shrink_px',0)-np.hypot(xx-x,yy-y),0,1).astype(np.float32)
    missing=(alpha>0)&~valid
    if missing.any():
        sm,sc=donor
        dx,dy,rr=sc
        u=np.clip(np.rint(dx+(xx-x)*rr/r).astype(int),0,w-1)
        v=np.clip(np.rint(dy+(yy-y)*rr/r).astype(int),0,h-1)
        usable=sm[v,u]&missing
        local[usable]=rgb[v[usable],u[usable]]
        remaining=missing&~usable
        if remaining.any() and valid.any():
            ix=distance_transform_edt(~valid,return_distances=False,return_indices=True)
            local[remaining]=local[tuple(ix[:,remaining])]
    return local,alpha,(int(xx[0,0]),int(yy[0,0]))


# Automatic framing.
def choose_crop(holes,left,right,owners,cfg):
    h,w=holes.shape
    margin=cfg['frame_margin_px']
    lo=np.floor(left-margin).astype(int)
    hi=np.ceil(right+margin).astype(int)
    base=(0,0,w,h)
    if (lo<0).any() or (hi>[w,h]).any():
        return base
    minimum=max((hi[0]-lo[0])/w,(hi[1]-lo[1])/h)
    integral=cv2.integral(holes.astype(np.uint8))
    indices=np.unique(owners)
    masks=[(owners==i).astype(np.uint8) for i in indices if i>0]
    constraints=[(cv2.integral(mask),mask.sum()*cfg['crop_min_instance_retention']) for mask in masks]
    best=(float(holes.mean()),-w*h,base)
    for scale in np.linspace(minimum,1,cfg['crop_steps']):
        cw,ch=int(np.ceil(w*scale)),int(np.ceil(h*scale))
        for x in np.linspace(max(0,hi[0]-cw),min(lo[0],w-cw),cfg['crop_grid']).astype(int):
            for y in np.linspace(max(0,hi[1]-ch),min(lo[1],h-ch),cfg['crop_grid']).astype(int):
                u,v=x+cw,y+ch
                if x<0 or y<0 or u>w or v>h:continue
                if any(t[v,u]-t[y,u]-t[v,x]+t[y,x]<minimum for t,minimum in constraints):
                    continue
                ratio=(integral[v,u]-integral[y,u]-integral[v,x]+integral[y,x])/(cw*ch)
                candidate=(ratio,-cw*ch,(int(x),int(y),int(u),int(v)))
                if candidate<best:best=candidate
    return best[-1]


def render(folder,out,segmenter,processor,depth_model,decode_pose,lama,cfg,plates):
    pil=Image.open(folder/'photo.png').convert('RGB')
    rgb=np.asarray(pil).copy()
    if np.mean(rgb[-1].min(axis=1)>cfg['scanline_rgb_min'])>cfg['scanline_min_fraction']:
        pil=pil.crop((0,0,pil.width,pil.height-1))
        rgb=np.asarray(pil).copy()
    h,w=rgb.shape[:2]
    shot=json.loads((folder/'arrow.json').read_text())
    arrow,arrow_direction=shot['origin'],shot['direction']
    clicks=json.loads((folder/'clicks.json').read_text()) if (folder/'clicks.json').exists() else []
    out.mkdir(parents=True,exist_ok=True)
    pil.save(out/'source.png')
    items=segment(pil,segmenter,processor,clicks,cfg)
    balls=[]; objects=[]
    for name,score,mask in items:
        if name=='ball':
            fitted=circle(mask,cfg)
            if fitted is not None:balls.append((mask,*fitted,score))
        else:objects.append((name,mask))
    detect=pil.copy()
    pen=ImageDraw.Draw(detect)
    for i,(_,v,_,_) in enumerate(balls):
        x,y,r=v
        pen.ellipse((x-r,y-r,x+r,y+r),outline='#55ffff',width=2)
        pen.text((x,y),str(i+1),fill='white',stroke_width=2,stroke_fill='black')
    detect.save(out/'detections.png')
    for i,(mask,*_) in enumerate(balls):
        cv2.imwrite(str(out/f'ball_{i+1:02d}.png'),mask.astype(np.uint8)*255)
    if not balls:raise ValueError('SAM 3 returned no usable ball masks')
    archived=plates/folder.name
    calibration=json.loads((archived/'metrics.json').read_text())
    original_depth, original_k=depth_prediction(rgb,depth_model,cfg,decode_pose)
    k=np.array(calibration['K_proposed'])
    n=np.array(calibration['plane_proposed'])
    d=calibration['plane_offset']
    inv=np.linalg.inv(k)
    fits=np.array([b[1] for b in balls])
    rays=np.c_[fits[:,:2],np.ones(len(fits))]@inv.T
    r=calibration['radius_proposed']
    centers=rays*((d+r)/(rays@n))[:,None]
    support=calibration['plane_support']
    depth=original_depth
    pivot=centers.mean(0)-r*n
    R=cv2.Rodrigues(n*np.deg2rad(cfg['angle_deg']))[0].T
    t=pivot-R@pivot
    cam=centers@R.T+t
    projected=cam@k.T
    uv=projected[:,:2]/projected[:,2:]
    rp=fits[:,2]*centers[:,2]/cam[:,2]
    target=int(np.argmin(np.linalg.norm(fits[:,:2]-arrow,axis=1)/fits[:,2]))
    target_ray=np.linalg.solve(k,np.r_[fits[target,:2]+cfg['path_radii']*fits[target,2]*
        np.array(arrow_direction)/max(np.linalg.norm(arrow_direction),1e-8),1])
    endpoint=target_ray*((d+r)/(target_ray@n))
    track=np.linspace(centers[target],endpoint,33)@R.T+t
    pp=track@k.T
    puv=pp[:,:2]/pp[:,2:]
    pr=rp[target]*cam[target,2]/track[:,2]
    eligible=np.array([(x-r>=0 and y-r>=0 and x+r<w and y+r<h) for x,y,r in fits])
    eligible[target]=True
    lo=np.minimum((uv[eligible]-rp[eligible,None]).min(0),(puv-pr[:,None]).min(0))
    hi=np.maximum((uv[eligible]+rp[eligible,None]).max(0),(puv+pr[:,None]).max(0))
    size=np.array([w,h])
    margin=cfg['frame_margin_px']+2
    zoom=min(1.,np.min((size-2*margin)/np.maximum(hi-lo,1)))
    shift=np.clip(np.zeros(2),margin-lo*zoom,size-margin-hi*zoom)
    target_k=np.diag([zoom,zoom,1.])@k
    target_k[:2,2]+=shift
    uv=uv*zoom+shift;rp*=zoom
    yy,xx=np.ogrid[:h,:w]
    archived_shape=rgb.shape[:2]
    erase=cv2.imread(str(archived/'mask.png'),0)>0
    clear=np.asarray(Image.open(archived/'hard_paste.png').convert('RGB')).copy()
    assert clear.shape[:2]==archived_shape and np.array_equal(clear[~erase],rgb[~erase])
    Image.fromarray(clear).save(out/'plate.png')
    target=int(np.argmin(np.linalg.norm(fits[:,:2]-arrow,axis=1)/fits[:,2]))
    x,y,pr=fits[target]
    target_mask=np.hypot(xx-x-.19*pr,yy-y-.34*pr)<cfg['target_shadow_extent']*pr
    target_mask|=balls[target][0]
    for j,(mask,*_) in enumerate(balls):
        if j!=target:target_mask&=~mask
    occluders=np.zeros((h,w),bool)
    felt=np.zeros((h,w),bool)
    for label,mask in objects:
        if label=='felt':felt|=mask
        else:occluders|=mask
    target_mask&=~occluders
    im=torch.as_tensor(rgb,device='cuda').permute(2,0,1)[None].float()/255
    holes=torch.as_tensor(target_mask,device='cuda')[None,None].float()
    pad=(0,(-w)%8,0,(-h)%8)
    with torch.inference_mode():
        raw=lama(torch.nn.functional.pad(im,pad,mode='reflect'),torch.nn.functional.pad(holes,pad,mode='reflect'))
    moving=rgb.copy()
    moving[target_mask]=np.uint8(raw[0,:,:h,:w].permute(1,2,0).clamp(0,1).cpu().numpy()*255+.5)[target_mask]
    Image.fromarray(moving).save(out/'moving_ball_plate.png')
    Image.fromarray(target_mask.astype(np.uint8)*255).save(out/'moving_ball_mask.png')
    ys,xs=np.where(target_mask)
    if len(xs):
        Image.fromarray(moving[max(0,ys.min()-22):ys.max()+23,max(0,xs.min()-22):xs.max()+23]).save(out/'moving_ball_crop_100.png')
    from scipy.ndimage import binary_fill_holes
    cloth=felt|erase
    for _,(cx,cy,rr),_,_ in balls:
        cloth|=np.hypot(xx-cx-.15*rr,yy-cy-.48*rr)<1.32*rr
    cloth=binary_fill_holes(cloth)&~occluders
    H=target_k@(R+np.outer(t,n)/d)@inv
    yy,xx=np.indices((h,w),dtype=np.float32)
    pix=np.stack((xx,yy,np.ones_like(xx)),axis=-1)
    rays_src=pix@inv.T
    xyz=rays_src*depth[...,None]
    ray_depth=d/np.einsum('...i,i->...',rays_src,n)
    xyz[erase]=rays_src[erase]*ray_depth[erase,None]
    coords=xyz@R.T+t
    q=coords@target_k.T
    vertices=np.ascontiguousarray(np.dstack((q[...,0]/q[...,2],q[...,1]/q[...,2],coords[...,2])),dtype=np.float32)
    warped_cloth=cv2.warpPerspective(cloth.astype(np.uint8)*255,H,(w,h))
    cloth_alpha=warped_cloth.astype(np.float32)/255
    fabric=cv2.warpPerspective(clear,H,(w,h)).astype(np.float32)
    frame=fabric*cloth_alpha[...,None]
    mesh=np.zeros((h,w,3),np.float32)
    mesh_depth=np.full((h,w),np.inf,np.float32)
    use=np.ascontiguousarray((~cloth)&np.isfinite(depth)&(depth>0),dtype=np.uint8)
    tex=np.ascontiguousarray(clear,dtype=np.float32)
    raster=ctypes.CDLL(str(Path(__file__).with_name('raster.so'))).mesh
    raster.argtypes=[ctypes.c_int,ctypes.c_int]+[ctypes.c_void_p]*3+[ctypes.c_float]+[ctypes.c_void_p]*2
    raster(w,h,vertices.ctypes.data,tex.ctypes.data,use.ctypes.data,cfg['mesh_depth_jump'],mesh.ctypes.data,mesh_depth.ctypes.data)
    # Read-only bookkeeping for the crop's instance-retention rule: re-rasterize the very same
    # mesh with per-instance indicator textures. The rendered RGB and depth are not touched.
    foreground=[(label,mask) for label,mask in objects if label!='felt']
    owner=np.zeros((h,w),np.int32)
    for g in range(0,len(foreground),3):
        indicator=np.zeros((h,w,3),np.float32)
        for c,(_,mask) in enumerate(foreground[g:g+3]):
            indicator[...,c]=mask
        hit=np.zeros((h,w,3),np.float32)
        zcopy=np.full((h,w),np.inf,np.float32)
        raster(w,h,vertices.ctypes.data,np.ascontiguousarray(indicator).ctypes.data,use.ctypes.data,
               cfg['mesh_depth_jump'],hit.ctypes.data,zcopy.ctypes.data)
        assert np.array_equal(zcopy,mesh_depth)
        for c in range(len(foreground[g:g+3])):
            owner[(hit[...,c]>.5)&(owner==0)]=g+c+1
    target_rays=pix@np.linalg.inv(target_k).T
    scaled_n=R@n
    table_depth=(d+scaled_n@t)/np.einsum('...i,i->...',target_rays,scaled_n)
    mesh_visible=np.isfinite(mesh_depth)&((cloth_alpha<.5)|(mesh_depth<table_depth))
    frame[mesh_visible]=mesh[mesh_visible]
    Image.fromarray(warped_cloth).save(out/'cloth_12.png')
    Image.fromarray(cloth.astype(np.uint8)*255).save(out/'cloth_source.png')
    Image.fromarray(np.uint8(np.clip(mesh,0,255))).save(out/'mesh_noncloth.png')
    Image.fromarray(np.uint8(np.clip(frame,0,255))).save(out/'mesh_plate.png')
    np.savez_compressed(out/'shared_camera.npz',K=k,target_K=target_k,R=R,t=t,n=n,d=d,
                        source_depth=depth,cloth=cloth,fabric=fabric.astype(np.uint8),cloth_alpha=cloth_alpha,
                        table_depth=table_depth,ball_centers=centers,r=r)
    if cfg.get('comparison_only'):
        (out/'metrics.json').write_text(json.dumps(dict(balls=len(balls),manual_clicks=len(clicks),
          mesh_noncloth_pixels=int(mesh_visible.sum()),uncovered_pixels=int(((cloth_alpha<.5)&~mesh_visible).sum()),
          plane_support=support),indent=2))
        return dict(balls=len(balls),median_error_px=None,manual_clicks=len(clicks),technical_flags=[])
    layers=[];info=[]
    lab=cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB)
    colors=np.array([np.median(lab[m],axis=0) for m,*_ in balls])
    visible=np.array([min(1,m.sum()/(np.pi*v[2]**2)) for m,v,_,_ in balls])
    for i,(m,v,q,score) in enumerate(balls):
        # Avoid carrying the adjacent ball's color or the rack edge into a completion.
        cleaned=m.copy()
        ys,xs=np.where(m)
        own=np.linalg.norm(lab[ys,xs].astype(float)-colors[i],axis=1)
        for j,color in enumerate(colors):
            if i==j or np.linalg.norm(color-colors[i])<cfg['same_color_lab_distance']:
                continue
            near=np.linalg.norm(lab[ys,xs].astype(float)-color,axis=1)
            alien=(near<cfg['foreign_color_cutoff']) & (own-near>cfg['foreign_color_margin'])
            cleaned[ys[alien],xs[alien]]=False
        if cleaned.sum()>=.6*m.sum():
            m=cleaned
        eligible=np.flatnonzero((np.linalg.norm(colors-colors[i],axis=1)<cfg['same_color_lab_distance'])&
                               (visible>visible[i]+.08)&(np.arange(len(balls))!=i))
        donor=int(eligible[np.argmax(visible[eligible])]) if len(eligible) and visible[i]<cfg['min_sprite_coverage'] else i
        tex,alpha,(x0,y0)=photo_sprite(rgb,m,v,(balls[donor][0],fits[donor]),cfg)
        s=rp[i]/v[2]
        M=np.array([[s,0,uv[i,0]-s*(v[0]-x0)],[0,s,uv[i,1]-s*(v[1]-y0)]])
        rgba=np.dstack([tex.astype(np.float32)*alpha[...,None],alpha])
        warped=cv2.warpAffine(rgba,M,(w,h),flags=cv2.INTER_LINEAR)
        near_depth=cam[i,2]-r*np.sqrt(np.maximum(0,1-((xx-uv[i,0])/rp[i])**2-((yy-uv[i,1])/rp[i])**2))
        layers.append((float(cam[i,2]),warped,near_depth.astype(np.float32),i))
        error=np.median(abs(np.linalg.norm(q-fits[i,:2],axis=1)-r*k[0,0]/centers[i,2]))
        info.append(dict(id=i+1,center=v[:2].tolist(),radius=float(v[2]),score=score,
                         median_error_px=float(error),template_id=donor+1,
                         template_status='same_color' if donor!=i else ('self_visible' if visible[i]<cfg['min_sprite_coverage'] else 'own_photo')))
    # Resolve overlapping layers by per-pixel depth; keep softened silhouettes.
    depth_buffer=np.where(mesh_visible,mesh_depth,np.inf).astype(np.float32)
    covered=(cloth_alpha>.01)|mesh_visible
    target_id=target
    ball_owner=np.zeros((h,w),np.int32)  # bookkeeping only: which sphere ends up in front
    for _,rgba,z,i in sorted(layers,key=lambda x:-x[0]):
        use=(z>0)&(z<depth_buffer)&(rgba[...,3]>.002)
        covered|=use
        frame[use]=frame[use]*(1-rgba[...,3][use,None])+rgba[...,:3][use]
        depth_buffer[use & (rgba[...,3]>.50)]=z[use & (rgba[...,3]>.50)]
        ball_owner[use & (rgba[...,3]>.50)]=i+1
    frame[~covered]=0
    first_holes=float((~covered).mean())
    Image.fromarray((~covered).astype(np.uint8)*255).save(out/'hole_mask_uncropped.png')
    Image.fromarray(np.uint8(np.clip(frame,0,255))).save(out/'plus12_uncropped.png')
    # Automatic framing: every fully photographed ball, the
    # target's arrow path, a fixed margin, fewest holes. Holes stay black; nothing is filled.
    projected_track=track@target_k.T
    path_uv=projected_track[:,:2]/projected_track[:,2:]
    path_radius=rp[target_id]*cam[target_id,2]/track[:,2]
    inside=np.array([(cx-pr_>=0 and cy-pr_>=0 and cx+pr_<w and cy+pr_<h) for cx,cy,pr_ in fits])
    inside[target_id]=True
    left=np.minimum((uv[inside]-rp[inside,None]).min(0),(path_uv-path_radius[:,None]).min(0))
    right=np.maximum((uv[inside]+rp[inside,None]).max(0),(path_uv+path_radius[:,None]).max(0))
    crop=choose_crop(~covered,left,right,np.where(mesh_visible,owner,0),cfg)
    x0,y0,x1,y1=crop
    region=np.s_[y0:y1,x0:x1]
    instance_checks=[dict(label=label,source_pixels=int(mask.sum()),drawn_pixels=int(((owner==j)&mesh_visible).sum()),
                          cropped_drawn_pixels=int(((owner==j)&mesh_visible)[region].sum()))
                     for j,(label,mask) in enumerate(foreground,1)]
    hole=~covered[region]
    Image.fromarray(hole.astype(np.uint8)*255).save(out/'hole_mask.png')
    Image.fromarray(np.uint8(np.clip(frame[region],0,255))).save(out/'plus12.png')
    expected=[]
    for i in range(len(balls)):
        disk=np.hypot(xx-uv[i,0],yy-uv[i,1])<rp[i]
        area=float(disk.sum())
        front=ball_owner==i+1
        expected.append(dict(id=i+1,u=float(uv[i,0]-x0),v=float(uv[i,1]-y0),radius=float(rp[i]),
            lab=colors[i].tolist(),source_fully_inside=bool(inside[i]),is_target=bool(i==target_id),
            front_fraction=float(front.sum()/max(area,1)),
            front_fraction_in_crop=float(front[region].sum()/max(area,1))))
    (out/'expected_balls.json').write_text(json.dumps(dict(crop=list(crop),width=x1-x0,height=y1-y0,balls=expected),indent=2))
    target=float(np.min(np.linalg.norm(fits[:,:2]-arrow,axis=1)/fits[:,2]))
    median=float(np.median([b['median_error_px'] for b in info]))
    concerns=[]
    if support<cfg['minimum_plane_support']:concerns.append('weak table-plane support')
    if median>cfg['max_median_error_px']:concerns.append('reprojection error exceeds threshold')
    if target>1.25:concerns.append('arrow does not match any ball')
    record=dict(hole_fraction=float(hole.mean()),uncropped_hole_fraction=first_holes,crop=list(crop),
                crop_contains_every_ball_and_path=bool((left>=np.array(crop[:2])).all() and (right<=np.array(crop[2:])).all()),
                foreground_visibility=instance_checks,target_id=target_id+1,balls=len(info),median_error_px=median,manual_clicks=len(clicks),plane_support=support,
                foreground_instances=len(objects),ball_details=info,technical_flags=concerns,
                quality_status='requires independent count and visual verification')
    (out/'metrics.json').write_text(json.dumps(record,indent=2))
    return record


def main():
    parser=argparse.ArgumentParser()
    for key in ('inputs','output','config','sam','vggt_repo','vggt_weights','lama','plates'):
        parser.add_argument(key,type=Path)
    a=parser.parse_args()
    cfg=json.loads(a.config.read_text())
    model=Sam3Model.from_pretrained(str(a.sam),dtype=torch.float32).cuda().eval()
    processor=Sam3Processor.from_pretrained(str(a.sam))
    sys.path.insert(0,str(a.vggt_repo))
    from vggt.models.vggt import VGGT
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri
    vggt=VGGT()
    vggt.load_state_dict(torch.load(a.vggt_weights,map_location='cpu',weights_only=True))
    vggt.cuda().eval()
    lama=torch.jit.load(str(a.lama),map_location='cuda').eval()
    a.output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for folder in sorted(p for p in a.inputs.iterdir() if (p/'photo.png').is_file()):
        try:
            metrics=render(folder,a.output/folder.name,model,processor,vggt,pose_encoding_to_extri_intri,lama,cfg,a.plates)
            rows.append([folder.name,metrics['balls'],metrics['median_error_px'],metrics['manual_clicks'],
                         '; '.join(metrics['technical_flags']) or 'pending visual audit'])
        except Exception as err:
            rows.append([folder.name,'','','',str(err)])
            import traceback
            traceback.print_exc()
        print(rows[-1],flush=True)
    with (a.output/'summary.csv').open('w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['scene','detected_balls','median_error_px','manual_clicks','flags'])
        writer.writerows(rows)


if __name__=='__main__':
    main()
