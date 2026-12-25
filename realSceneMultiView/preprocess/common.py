"""Shared native-resolution reconstruction from a photo, arrow and optional click prompts."""
import argparse
import csv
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
    alpha=np.clip(r+.65-np.hypot(xx-x,yy-y),0,1).astype(np.float32)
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


def render(folder,out,segmenter,processor,depth_model,decode_pose,lama,cfg):
    pil=Image.open(folder/'photo.png').convert('RGB')
    rgb=np.asarray(pil).copy()
    if np.mean(rgb[-1].min(axis=1)>cfg['scanline_rgb_min'])>cfg['scanline_min_fraction']:
        pil=pil.crop((0,0,pil.width,pil.height-1))
        rgb=np.asarray(pil).copy()
    h,w=rgb.shape[:2]
    arrow=json.loads((folder/'arrow.json').read_text())['origin']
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
    all_ball=np.maximum.reduce([item[0] for item in balls])
    if objects:occ=np.maximum.reduce([m for _,m in objects])
    else:occ=np.zeros((h,w),bool)
    depth,k=depth_prediction(rgb,depth_model,cfg,decode_pose)
    n,d,support=table_plane(rgb,depth,k,all_ball|occ,cfg)
    inv=np.linalg.inv(k)
    fits=np.array([b[1] for b in balls])
    rays=np.c_[fits[:,:2],np.ones(len(fits))]@inv.T
    apparent=fits[:,2]/np.sqrt(k[0,0]*k[1,1])
    radii=apparent*d/((rays@n)-apparent)
    good=np.isfinite(radii)&(radii>0)
    if not good.any():raise ValueError('all modeled radii were invalid')
    r=float(np.median(radii[good]))
    centers=rays*((d+r)/(rays@n))[:,None]
    if (centers[:,2]<=r).any():raise ValueError('ball behind source camera')
    pivot=centers.mean(0)-r*n
    R=cv2.Rodrigues(n*np.deg2rad(cfg['angle_deg']))[0].T
    t=pivot-R@pivot
    cam=centers@R.T+t
    projected=cam@k.T
    uv=projected[:,:2]/projected[:,2:]
    rp=fits[:,2]*centers[:,2]/cam[:,2]
    lo=(uv-rp[:,None]).min(0);hi=(uv+rp[:,None]).max(0)
    size=np.array([w,h])
    zoom=min(1.,np.min((size-2*cfg['output_margin'])/np.maximum(hi-lo,1)))
    shift=np.clip(np.zeros(2),cfg['output_margin']-lo*zoom,size-cfg['output_margin']-hi*zoom)
    target_k=np.diag([zoom,zoom,1.])@k
    target_k[:2,2]+=shift
    uv=uv*zoom+shift;rp*=zoom
    yy,xx=np.ogrid[:h,:w]
    e=cfg['foreground_erase_dilate_px']
    erase=cv2.dilate(occ.astype(np.uint8),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*e+1,2*e+1)))>0
    expanded=[]
    for mask,fit,_,_ in balls:
        x,y,pr=fit
        thickness=max(1,round(pr*cfg['shadow_dilate_radius_fraction']))
        guard=cv2.dilate(mask.astype(np.uint8),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*thickness+1,2*thickness+1)))>0
        guard|=np.hypot(xx-x,yy-y)<pr+thickness
        expanded.append(guard)
        erase|=guard|(np.hypot(xx-x-.15*pr,yy-y-.30*pr)<cfg['shadow_extent']*pr)
    cv2.imwrite(str(out/'remove_mask.png'),erase.astype(np.uint8)*255)
    im=torch.as_tensor(rgb,device='cuda').permute(2,0,1)[None].float()/255
    holes=torch.as_tensor(erase,device='cuda')[None,None].float()
    pad=(0,(-w)%8,0,(-h)%8)
    with torch.inference_mode():
        filled=lama(torch.nn.functional.pad(im,pad,mode='reflect'),torch.nn.functional.pad(holes,pad,mode='reflect'))
    clear=rgb.copy()
    clear[erase]=np.uint8(filled[0,:,:h,:w].permute(1,2,0).clamp(0,1).cpu().numpy()*255+.5)[erase]
    assert np.array_equal(clear[~erase],rgb[~erase])
    Image.fromarray(clear).save(out/'plate.png')
    H=target_k@(R+np.outer(t,n)/d)@inv
    frame=cv2.warpPerspective(clear,H,(w,h)).astype(np.float32)
    lumin=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(np.float32)
    base=cv2.cvtColor(clear,cv2.COLOR_RGB2GRAY).astype(np.float32)
    guard=np.maximum.reduce(expanded)|occ
    distances=np.stack([np.hypot((xx-v[0]-.15*v[2])/v[2],(yy-v[1]-.30*v[2])/v[2]) for v in fits])
    owners=np.argmin(distances,axis=0)
    for i,(_,fit,_,_) in enumerate(balls):
        support_mask=(owners==i)&(distances[i]<cfg['shadow_extent'])
        known=support_mask&~guard
        negative=np.clip(1-lumin/np.maximum(base,8),0,cfg['shadow_max_darkening'])
        num=gaussian_filter(negative*known,max(1.,fit[2]*cfg['shadow_smooth_radius_fraction']))
        den=gaussian_filter(known.astype(np.float32),max(1.,fit[2]*cfg['shadow_smooth_radius_fraction']))
        smooth=num/np.maximum(den,.01)
        dark=np.where(known,.65*negative+.35*smooth,smooth)
        dark*=np.clip((cfg['shadow_extent']-distances[i])/.32,0,1)*support_mask
        dark=gaussian_filter(dark,1.1)
        cv2.imwrite(str(out/f'shadow_{i+1:02d}.png'),np.uint8(np.clip(1-dark,0,1)*255))
        frame*=1-cv2.warpPerspective(dark,H,(w,h))[...,None]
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
        layers.append((float(cam[i,2]),warped,near_depth.astype(np.float32)))
        error=np.median(abs(np.linalg.norm(q-fits[i,:2],axis=1)-r*k[0,0]/centers[i,2]))
        info.append(dict(id=i+1,center=v[:2].tolist(),radius=float(v[2]),score=score,
                         median_error_px=float(error),template_id=donor+1,
                         template_status='same_color' if donor!=i else ('self_visible' if visible[i]<cfg['min_sprite_coverage'] else 'own_photo')))
    # Lift each foreground instance using its own measured depth plane.
    for label,mask in objects:
        iy,ix=np.where(mask & np.isfinite(depth)&(depth>0))
        if not len(ix):continue
        sample=np.c_[ix[::5],iy[::5],np.ones(len(ix[::5]))]@inv.T*depth[iy[::5],ix[::5],None]
        level=float(np.median(sample@n))
        if abs(level)<1e-6:continue
        alpha=gaussian_filter(mask.astype(np.float32),cfg['alpha_sigma'])
        H_obj=target_k@(R+np.outer(t,n)/level)@inv
        rgba=np.dstack([rgb.astype(np.float32)*alpha[...,None],alpha])
        warped=cv2.warpPerspective(rgba,H_obj,(w,h))
        z=float(np.median((sample@R.T+t)[:,2]))
        # Intersect each destination ray with the foreground layer plane.
        direction=R@n
        intr=np.linalg.inv(target_k)
        rx=intr[0,0]*xx+intr[0,2]
        ry=intr[1,1]*yy+intr[1,2]
        denom=direction[0]*rx+direction[1]*ry+direction[2]
        layer_depth=np.divide(level+direction@t,denom,out=np.full((h,w),np.inf),where=abs(denom)>1e-6)
        layers.append((z,warped,layer_depth.astype(np.float32)))
    # Resolve overlapping layers by per-pixel depth; keep softened silhouettes.
    depth_buffer=np.full((h,w),np.inf,np.float32)
    for _,rgba,z in sorted(layers,key=lambda x:-x[0]):
        use=(z>0)&(z<depth_buffer)&(rgba[...,3]>.002)
        frame[use]=frame[use]*(1-rgba[...,3][use,None])+rgba[...,:3][use]
        depth_buffer[use & (rgba[...,3]>.50)]=z[use & (rgba[...,3]>.50)]
    Image.fromarray(np.uint8(np.clip(frame,0,255))).save(out/'plus12.png')
    target=float(np.min(np.linalg.norm(fits[:,:2]-arrow,axis=1)/fits[:,2]))
    median=float(np.median([b['median_error_px'] for b in info]))
    concerns=[]
    if support<cfg['minimum_plane_support']:concerns.append('weak table-plane support')
    if median>cfg['max_median_error_px']:concerns.append('reprojection error exceeds threshold')
    if target>1.25:concerns.append('arrow does not match any ball')
    record=dict(balls=len(info),median_error_px=median,manual_clicks=len(clicks),plane_support=support,
                foreground_instances=len(objects),ball_details=info,technical_flags=concerns,
                quality_status='requires independent count and visual verification')
    (out/'metrics.json').write_text(json.dumps(record,indent=2))
    return record


def main():
    parser=argparse.ArgumentParser()
    for key in ('inputs','output','config','sam','vggt_repo','vggt_weights','lama'):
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
            metrics=render(folder,a.output/folder.name,model,processor,vggt,pose_encoding_to_extri_intri,lama,cfg)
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
