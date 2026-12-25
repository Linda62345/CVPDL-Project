"""Native-size plate and calibration audit. Emits no novel-view render."""
import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from PIL import Image
from scipy.optimize import least_squares
import torch
from transformers import Sam3Model, Sam3Processor

from common import depth_prediction, segment, table_plane


def cloth_mask(image,depth,k,n,d,exclude,ball,cfg):
    h,w=depth.shape
    y,x=np.indices((h,w))
    ray=np.stack([x,y,np.ones_like(x)],axis=-1)@np.linalg.inv(k).T
    near=abs(np.einsum('...i,i->...',ray,n)*depth-d)<.055*abs(d)
    hsv=cv2.cvtColor(image,cv2.COLOR_RGB2HSV)
    middle=(x>w*.12)&(x<w*.88)&(y>h*.23)&(y<h*.82)&near&~exclude&~ball
    vivid=middle&(hsv[...,1]>45)
    if vivid.sum()>.22*middle.sum():
        hue=np.bincount(hsv[...,0][vivid],minlength=180).argmax()
        dh=abs(hsv[...,0].astype(int)-hue)
        matched=(np.minimum(dh,180-dh)<cfg['cloth_hue_tolerance'])&(hsv[...,1]>30)
    else:
        level=float(np.median(hsv[...,2][middle])) if middle.any() else 128
        matched=(hsv[...,1]<74)&(abs(hsv[...,2].astype(float)-level)<65)
    support=(near&matched&~exclude).astype(np.uint8)
    s=cfg['cloth_close']|1
    support=cv2.morphologyEx(support,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(s,s)))
    contours,_=cv2.findContours(support,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    output=np.zeros((h,w),np.uint8)
    if contours:
        hull=cv2.convexHull(max(contours,key=cv2.contourArea))
        cv2.fillConvexPoly(output,hull,1)
    # If the photograph is predominantly cloth and no separate rail/background
    # band is visible, use the boundary of the photograph as the support.
    if support.mean()>.85:
        output[:]=1
    return (output>0)&~exclude


def fill_felt(rgb,lma,erase,cloth,cfg):
    result=lma.copy()
    count,ids,stats,_=cv2.connectedComponentsWithStats(erase.astype(np.uint8))
    rng=np.random.default_rng(cfg['seed'])
    audit=[]
    for i in range(1,count):
        x,y,w,h,area=stats[i]
        span=max(w,h)
        pad=max(22,round(span*cfg['texture_window']*.45))
        y0,x0=max(0,y-pad),max(0,x-pad)
        y1,x1=min(rgb.shape[0],y+h+pad),min(rgb.shape[1],x+w+pad)
        box=np.s_[y0:y1,x0:x1]
        target=(ids[box]==i)&cloth[box]
        if not target.any():continue
        source=cloth[box]&~erase[box]
        if source.sum()<50:continue
        sy,sx=np.indices(source.shape,dtype=np.float32)
        f=np.stack([np.ones_like(sx),sx/max(1,w),sy/max(1,h)],axis=-1)
        data=rgb[box].astype(np.float32)
        good=source.copy()
        for _ in range(3):
            fit=np.linalg.lstsq(f[good][::3],data[good][::3],rcond=None)[0]
            smooth=np.einsum('...i,ij->...j',f,fit)
            residual=np.linalg.norm(data-smooth,axis=-1)
            cutoff=np.quantile(residual[source],.75)
            good=source&(residual<=cutoff)
            if good.sum()<50:
                good=source
        # Retain surrounding low-frequency shadows. Suppress reconstructed
        # ball silhouettes with the robust neighboring cloth estimate.
        detail=data-cv2.GaussianBlur(data,(0,0),2)
        sigma=max(cfg['texture_noise_floor'],float(np.median(abs(detail[good])))*1.48)
        patch=smooth+cv2.GaussianBlur(rng.normal(0,sigma,source.shape).astype(np.float32),(0,0),.55)[...,None]
        # Propagate near-boundary illumination into the replacement, so
        # retained shadow pixels do not terminate at the hard body edge.
        dark=np.clip(data-smooth,-62,10)
        mask_ids=ids[box]==i
        distance=cv2.distanceTransform(mask_ids.astype(np.uint8),cv2.DIST_L2,5)
        sigma=cfg['shadow_transition_px']*.38
        weight=cv2.GaussianBlur(source.astype(np.float32),(0,0),sigma)
        numerator=cv2.GaussianBlur(dark*source[...,None],(0,0),sigma)
        extension=numerator/np.maximum(weight[...,None],.03)
        patch+=extension*np.exp(-distance[...,None]/cfg['shadow_transition_px'])
        old=result[box][target].astype(float)
        audit.append(dict(component=i,pixels=int(target.sum()),raw_model_deviation_rgb=float(np.median(np.linalg.norm(old-patch[target],axis=1)))))
        result[box][target]=np.uint8(np.clip(patch[target],0,255)+.5)
    return result,audit


def calibrate(k,n,d,balls,masks,cfg):
    circles=np.array([[*b['center'],b['radius']] for b in balls])
    contours=[]
    for mask in masks:
        edges=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
        q=max(edges,key=cv2.contourArea)[:,0].astype(float)
        contours.append(q)
    rays=np.c_[circles[:,:2],np.ones(len(circles))]
    pr=circles[:,2]/np.sqrt(k[0,0]*k[1,1])
    r0=float(np.median(pr*d/((rays@np.linalg.inv(k).T)@n-pr)))
    e=np.cross(n,[1,0,0]);e/=max(np.linalg.norm(e),1e-8)
    f=np.cross(n,e)
    def geometry(q):
        K=k.astype(float).copy()
        K[0,0]*=np.exp(q[0]);K[1,1]*=np.exp(q[0])
        N=n+q[1]*e+q[2]*f;N/=np.linalg.norm(N)
        R=r0*np.exp(q[3])
        v=rays@np.linalg.inv(K).T
        depth=(d+R)/(v@N)
        return K,N,R,depth,R*K[0,0]/depth
    def errors(q):
        predicted=geometry(q)[-1]
        return [np.linalg.norm(qp-c[:2],axis=1)-pr for qp,c,pr in zip(contours,circles,predicted)]
    def score(q):
        return float(np.median([np.median(abs(v)) for v in errors(q)]))
    zero=np.zeros(4)
    best=zero
    if len(balls)>=3:
        def objective(q):
            return np.concatenate([v[::3]/np.sqrt(len(v[::3])) for v in errors(q)]+[
                q[:1]*cfg['focal_prior']*min(circles[:,2]),
                q[1:3]*cfg['plane_prior']*min(circles[:,2])])
        fit=least_squares(objective,zero,bounds=([-.6,-.45,-.45,-.6],[.6,.45,.45,.6]),loss='soft_l1').x
        if score(fit)<=score(zero)+cfg['max_projection_loss_px']:
            best=fit
    K,N,R,depth,predicted=geometry(best)
    return dict(before_px=score(zero),after_px=score(best),K_before=k.tolist(),K_proposed=K.tolist(),
        plane_before=n.tolist(),plane_proposed=N.tolist(),radius_proposed=R,predicted_radius_px=predicted.tolist(),
        candidate_adopted=bool(np.any(best)),plane_offset=d)


def main():
    p=argparse.ArgumentParser()
    for key in ('inputs','baseline','out','config','sam','vendor','vggt','lama'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    cfg=json.loads(a.config.read_text())
    sys.path.insert(0,str(a.vendor))
    from vggt.models.vggt import VGGT
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri
    sam=Sam3Model.from_pretrained(str(a.sam),dtype=torch.float32).cuda().eval()
    proc=Sam3Processor.from_pretrained(str(a.sam))
    prompts=dict(cfg)
    prompts['prompts']={k:v for k,v in cfg['prompts'].items() if k!='ball'}
    prompts['prompts']['felt']=cfg['cloth_prompt']
    vggt=VGGT()
    vggt.load_state_dict(torch.load(a.vggt,map_location='cpu',weights_only=True))
    vggt.cuda().eval()
    lama=torch.jit.load(str(a.lama),map_location='cuda').eval()
    for inp in sorted(a.inputs.iterdir()):
        if not (inp/'photo.png').exists():continue
        old=a.baseline/inp.name
        out=a.out/inp.name
        out.mkdir(parents=True,exist_ok=True)
        im=Image.open(old/'source.png').convert('RGB')
        rgb=np.asarray(im).copy()
        h,w=rgb.shape[:2]
        meta=json.loads((old/'metrics.json').read_text())
        masks=[cv2.imread(str(old/f'ball_{i+1:02d}.png'),0)>0 for i in range(meta['balls'])]
        ball=np.maximum.reduce(masks)
        objects=segment(im,sam,proc,[],prompts)
        occ=np.zeros((h,w),bool)
        table=[]
        for label,_,mask in objects:
            if label=='felt':table.append(mask)
            else:occ|=mask
        depth,k=depth_prediction(rgb,vggt,cfg,pose_encoding_to_extri_intri)
        n,d,support=table_plane(rgb,depth,k,ball|occ,cfg)
        cloth=cloth_mask(rgb,depth,k,n,d,occ,ball,cfg)
        if table:
            support_mask=max(table,key=np.count_nonzero)
            if support_mask.mean()>=cfg['cloth_min_area']:
                contours,_=cv2.findContours(support_mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
                bed=np.zeros((h,w),np.uint8)
                cv2.fillConvexPoly(bed,cv2.convexHull(max(contours,key=cv2.contourArea)),1)
                cloth=(bed>0)&~occ
        # Include the antialiased body boundary without selecting the cast shadow.
        mask=ball.astype(np.uint8)
        for b in meta['ball_details']:
            x,y=b['center'];r=b['radius']
            cv2.circle(mask,(round(x),round(y)),round(r),1,-1)
        pad=cfg['body_pad'];join=cfg['join_px']
        mask=cv2.dilate(mask,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*pad+1,)*2))
        mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*join+1,)*2))>0
        mask&=~occ
        tensor=torch.as_tensor(rgb,device='cuda').permute(2,0,1)[None].float()/255
        holes=torch.as_tensor(mask,device='cuda')[None,None].float()
        padding=(0,(-w)%8,0,(-h)%8)
        with torch.inference_mode():
            filled=lama(torch.nn.functional.pad(tensor,padding,mode='reflect'),torch.nn.functional.pad(holes,padding,mode='reflect'))
        raw=np.uint8(filled[0,:,:h,:w].permute(1,2,0).clamp(0,1).cpu().numpy()*255+.5)
        pasted=rgb.copy()
        pasted[mask]=raw[mask]
        final,patches=fill_felt(rgb,pasted,mask,cloth,cfg)
        assert np.array_equal(final[~mask],rgb[~mask])
        overlay=rgb.copy()
        overlay[cloth]=np.uint8(.55*rgb[cloth]+.45*np.array([30,244,169]))
        overlay[occ]=np.uint8(.45*rgb[occ]+.55*np.array([253,102,53]))
        for name,array in [('source',rgb),('mask',mask.astype(np.uint8)*255),('raw_lama',raw),('hard_paste',pasted),
                           ('plate',final),('cloth_overlay',overlay),('cloth_mask',cloth.astype(np.uint8)*255)]:
            Image.fromarray(array).save(out/f'{name}.png')
        report=calibrate(k,n,d,meta['ball_details'],masks,cfg)
        report.update(plane_support=support,mask_pixels=int(mask.sum()),outside_changed_pixels=0,
                      cloth_pixels=int(cloth.sum()),felt_components=patches,original_ball_count=len(masks),
                      original_centers=[b['center'] for b in meta['ball_details']])
        (out/'metrics.json').write_text(json.dumps(report,indent=2))
        print(inp.name,round(report['before_px'],2),round(report['after_px'],2),len(patches),flush=True)


if __name__=='__main__':main()
