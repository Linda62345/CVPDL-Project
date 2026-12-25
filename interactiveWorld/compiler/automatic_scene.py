"""Automatic, bounded-domain photo -> rigid scene, with no per-image annotations.

Borrowed perception: Grounding DINO, SAM2.1 Tiny, Depth Anything V2 Small.
Our scene compiler fits a shared support frame, grounds persistent primitives,
records uncertainty and emits the same schema for every input photograph.
This does not solve arbitrary object shape, material or joint inference.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps

CONFIG=dict(prompt='ball. domino. block. cube. table. floor. ground.',threshold=.23,text_threshold=.23,
            tile_grid=2,tile_overlap=.15,focal_ratio=1.2,canonical_object_span_m=.09,
            supported_shapes=['sphere','box'],geometry='support-grounded primitives',seed=47,
            mask_iou_threshold=.6,version='automatic-rigid-v4',max_support_gap_fraction=.12)


def category(label):
    if 'board' in label:return 'support'
    if 'ball' in label:return 'sphere'
    if any(t in label for t in ['domino','block','cube','cylinder','duck','chess','toy car','rigid object']):return 'box'
    if any(t in label for t in ['table','floor','ground']):return 'support'
    return None


def nms(items,threshold=.4):
    kept=[]
    for item in sorted(items,key=lambda d:-d['score']):
        a=np.array(item['box']);reject=False
        for other in kept:
            if item['kind']!=other['kind']:continue
            b=np.array(other['box']);wh=np.maximum(0,np.minimum(a[2:],b[2:])-np.maximum(a[:2],b[:2]));inter=wh.prod()
            union=np.prod(a[2:]-a[:2])+np.prod(b[2:]-b[:2])-inter
            if inter/max(union,1) > threshold:reject=True;break
        if not reject:kept.append(item)
    return kept


def refine_contacts(objects,iterations=120):
    """Symmetric overlap correction, with displacement explicitly reported."""
    positions=np.array([o['position'][:2] for o in objects]);initial=positions.copy()
    def radius(o,axis):
        if o['shape']=='sphere':return o['radius']
        c,s=abs(np.cos(o['yaw'])),abs(np.sin(o['yaw']));a,b=o['size'][:2]
        return ((c*a+s*b) if axis==0 else (s*a+c*b))/2
    def conflicts():
        pairs=[]
        for i,a in enumerate(objects):
            for j in range(i):
                b=objects[j];delta=positions[i]-positions[j]
                if a['shape']==b['shape']=='sphere':
                    dist=np.linalg.norm(delta);pen=a['radius']+b['radius']-dist
                    if pen>1e-5:pairs.append((i,j,delta/max(dist,1e-8) if dist>1e-8 else np.array([1.,0]),pen))
                else:
                    pen=np.array([radius(a,k)+radius(b,k)-abs(delta[k]) for k in range(2)])
                    if min(pen)>1e-5:
                        axis=int(np.argmin(pen));normal=np.zeros(2);normal[axis]=1 if delta[axis]>=0 else -1
                        pairs.append((i,j,normal,pen[axis]))
        return pairs
    before=len(conflicts())
    for _ in range(iterations):
        pairs=conflicts()
        if not pairs:break
        for i,j,normal,penetration in pairs:
            correction=normal*(penetration+1e-5)*.51;positions[i]+=correction;positions[j]-=correction
    for o,p in zip(objects,positions):o['position'][:2]=p.tolist()
    return dict(overlap_pairs_before=before,overlap_pairs_after=len(conflicts()),
                max_position_correction_m=float(np.max(np.linalg.norm(positions-initial,axis=1))),
                correction_method='Conservative XY contact projection',original_positions=initial.tolist())


def deduplicate_instances(observations,threshold=.6):
    """Resolve the same physical instance being named both 'ball' and 'block'."""
    kept=[];discarded=[]
    def quality(o):
        if o['kind']!='sphere':return o['score']
        cs,_=cv2.findContours(o['mask'].astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if not cs:return o['score']
        c=max(cs,key=cv2.contourArea);roundness=4*np.pi*cv2.contourArea(c)/max(cv2.arcLength(c,True)**2,1)
        return o['score']+(.08 if roundness>.8 else 0)
    for o in sorted(observations,key=lambda d:-quality(d)):
        if o['kind']=='support':kept.append(o);continue
        mask=o['mask'];duplicate=None
        for k in kept:
            if k['kind']=='support':continue
            inter=np.count_nonzero(mask&k['mask']);union=np.count_nonzero(mask|k['mask'])
            if inter/max(union,1)>threshold or (inter/max(min(mask.sum(),k['mask'].sum()),1)>.9 and min(mask.sum(),k['mask'].sum())/max(mask.sum(),k['mask'].sum())>.4):duplicate=k;break
        if duplicate is None:kept.append(o)
        else:discarded.append(dict(label=o['label'],reason='duplicate mask instance',kept_label=duplicate['label']))
    return kept,discarded


def support_frame(depth,mask,focal,seed=47):
    """Robustly fit a plane from automatically selected support pixels.

    Relative inverse depth has unknown affine calibration. The returned frame
    is a proxy; its RANSAC residual is a diagnostic, not metric scene accuracy.
    """
    h,w=depth.shape;yy,xx=np.indices((h,w));lo,hi=np.percentile(depth,[2,98])
    rho=.2+.8*np.clip((depth-lo)/max(hi-lo,1e-6),0,1);z=1/rho
    xyz=np.stack([(xx-w/2)/focal*z,(yy-h/2)/focal*z,z],-1)
    points=xyz[mask];rng=np.random.default_rng(seed)
    if len(points)<150:raise ValueError('Insufficient automatically segmented support surface')
    if len(points)>3500:points=points[rng.choice(len(points),3500,replace=False)]
    best=None
    for _ in range(250):
        a,b,c=points[rng.choice(len(points),3,replace=False)];n=np.cross(b-a,c-a);norm=np.linalg.norm(n)
        if norm<1e-8:continue
        n/=norm;d=-n@a;res=np.abs(points@n+d);inliers=res<.035
        score=inliers.sum()
        if best is None or score>best[0]:best=(score,inliers)
    if best is None or best[0]<len(points)*.25:raise ValueError('No reliable common support plane')
    q=points[best[1]];origin=np.median(q,axis=0);_,_,vh=np.linalg.svd(q-q.mean(0),full_matrices=False);normal=vh[-1]
    if normal@origin>0:normal=-normal
    right=np.array([1.,0,0]);right-=normal*(right@normal);right/=np.linalg.norm(right)
    away=np.cross(normal,right);basis=np.stack([right,away,normal],axis=1)
    return xyz,origin,basis,dict(inlier_fraction=float(best[0]/len(points)),plane_residual_proxy=float(np.median(np.abs((q-origin)@normal))))


def compile_world(rgb,depth,observations,root,config=CONFIG):
    """No filenames, scene names, individual coordinates or expected counts are consulted."""
    observations,duplicates=deduplicate_instances(observations,config['mask_iou_threshold'])
    h,w=rgb.shape[:2];f=max(w,h)*config['focal_ratio'];union=np.zeros((h,w),bool)
    dynamic=[o for o in observations if o['kind']!='support']
    accepted=[];pre_rejected=[]
    for o in dynamic:
        m=o['mask'];cs,_=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if not cs:continue
        solidity=m.sum()/max(cv2.contourArea(cv2.convexHull(np.concatenate(cs))),1)
        if o['kind']=='box' and ((solidity<.68 and not (config.get('allow_nonconvex_single_instances') and o.get('single_instance_proposal'))) or ('domino' in o['label'] and m.sum()>w*h*.045)):
            pre_rejected.append(dict(label=o['label'],reason='group/nonconvex mask excluded before support fitting'));continue
        accepted.append(o)
    dynamic=accepted
    if config.get('occlusion_aware_contact'):
        typical_area=np.median([o['mask'].sum() for o in dynamic]) if dynamic else 0
        for o in dynamic:
            yy,xx=np.nonzero(o['mask']);bottom=yy>=np.percentile(yy,95);neighbors=[]
            for other in dynamic:
                if other is o or other['mask'].sum()>typical_area*3.5 or other['box'][3]<o['box'][3]+5:continue
                near=cv2.dilate(other['mask'].astype('uint8'),np.ones((7,7),'uint8'))
                if np.any(near[yy[bottom],xx[bottom]]):neighbors.append(other['label'])
            o['support_occluded']=bool(neighbors);o['occluder_labels']=neighbors
    for o in dynamic:union|=o['mask']
    supports=[o for o in observations if o['kind']=='support']
    if supports:
        support=max(supports,key=lambda o:o['mask'].sum())['mask'].copy()
    else:
        support=np.indices((h,w))[0]>h*.5
    support &= ~cv2.dilate(union.astype(np.uint8),np.ones((11,11),np.uint8)).astype(bool)
    xyz,origin,basis,plane=support_frame(depth,support,f,config['seed'])
    camera_proxy=-origin@basis
    point_world=(xyz-origin)@basis
    preliminary=[];rejected=duplicates+pre_rejected
    support_distance=cv2.distanceTransform((~max(supports,key=lambda o:o['mask'].sum())['mask']).astype(np.uint8),cv2.DIST_L2,3) if supports else None
    for o in dynamic:
        mask=o['mask'];ys,xs=np.nonzero(mask)
        if len(xs)<35:rejected.append(dict(label=o['label'],reason='mask too small'));continue
        bottom=ys>=np.percentile(ys,97);px=int(np.median(xs[bottom]));py=int(np.percentile(ys,99))
        if not config.get('contact_depth_filter') and support_distance is not None and support_distance[py,px]>max(8,h*config['max_support_gap_fraction']):
            rejected.append(dict(label=o['label'],reason='no visible support relationship; background or stacked/suspended object'));continue
        # A group-level domino detection must not become one giant fabricated block.
        if 'domino' in o['label'] and mask.sum()>w*h*.045:
            rejected.append(dict(label=o['label'],reason='group detection, not individual instance'));continue
        contours,_=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        hull=cv2.convexHull(np.concatenate(contours));solidity=float(mask.sum()/max(cv2.contourArea(hull),1))
        if o['kind']=='box' and solidity<.68 and not (config.get('allow_nonconvex_single_instances') and o.get('single_instance_proposal')):
            rejected.append(dict(label=o['label'],reason='non-convex group or unsupported structure',solidity=solidity));continue
        world_points=point_world[mask];a,b=np.percentile(world_points,[5,95],axis=0)
        span=np.maximum(b-a,1e-3)
        preliminary.append((o,span,world_points))
    if config.get('contact_depth_filter') and preliminary:
        # Consensus contact height can recover an unlabelled board/tabletop above
        # the initially segmented support. All object feet vote; no identities/counts.
        feet=[]
        for o,_,_ in preliminary:
            yy,xx=np.nonzero(o['mask']);low=yy>=np.percentile(yy,97)
            feet.append(float(np.median(point_world[yy[low],xx[low],2])))
        feet=np.array(feet);band=config.get('contact_cluster_band',.025)
        voters=np.array([not item[0].get('support_occluded',False) for item in preliminary]);voters=voters if voters.sum()>=3 else np.ones(len(feet),bool)
        hypotheses=[(np.abs(feet-v)<=band)&voters for v in feet[voters]]
        best=max(hypotheses,key=lambda m:(int(m.sum()),-abs(float(np.median(feet[m])))))
        altitude=float(np.median(feet[best]));tolerance=max(band,min(.08,plane['plane_residual_proxy']*4))
        filtered=[]
        for item,height in zip(preliminary,feet):
            extrapolate=(config.get('allow_occluded_support_extrapolation',True)
                         and item[0].get('support_occluded') and height>altitude)
            if abs(height-altitude)>tolerance and not extrapolate:
                rejected.append(dict(label=item[0]['label'],reason='depth-inconsistent common support contact',residual_proxy=float(height-altitude)))
            else:filtered.append(item)
        preliminary=filtered;origin=origin+basis[:,2]*altitude;camera_proxy=-origin@basis
        plane.update(contact_altitude_proxy=altitude,contact_tolerance_proxy=tolerance,contact_votes=len(feet),contact_inliers=len(preliminary))
    if not preliminary:raise ValueError('No supported individual rigid objects detected')
    typical=np.median([max(s[0],s[1],s[2]) for _,s,_ in preliminary])
    scale=config['canonical_object_span_m']/max(typical,1e-4)
    eye=camera_proxy*scale;objects=[]
    def ray_at(u,v,height):
        ray=np.array([(u-w/2)/f,(v-h/2)/f,1.])@basis
        if abs(ray[2])<1e-6:raise ValueError('Object ray parallel to support plane')
        t=(height-eye[2])/ray[2]
        if t<=0:raise ValueError('Object support intersection behind camera')
        return eye+t*ray
    for o,span,world_points in preliminary:
        mask=o['mask'];ys,xs=np.nonzero(mask);color=np.median(rgb[cv2.erode(mask.astype(np.uint8),np.ones((3,3),np.uint8))>0],axis=0)
        if not np.isfinite(color).all():color=np.median(rgb[mask],axis=0)
        if o['kind']=='sphere':
            contours,_=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);contour=max(contours,key=cv2.contourArea)
            (u,v),rp=cv2.minEnclosingCircle(contour)
            # Jointly solve projected radius r_px=f*r/t and support r=e_z+t*q_z.
            # Relative-depth object values alone cannot determine a consistent radius.
            ray=np.array([(u-w/2)/f,(v-h/2)/f,1.])@basis;k=rp/f
            distance=eye[2]/(k-ray[2]);radius=float(k*distance)
            if distance<=0 or not np.isfinite(radius):
                rejected.append(dict(label=o['label'],reason='inconsistent sphere silhouette/support constraint'));continue
            center=ray_at(u,v,radius);size=[radius*2]*3;yaw=0;shape='sphere';mass=1000*4/3*np.pi*radius**3
        else:
            bottom=ys>=np.percentile(ys,97);u=float(np.median(xs[bottom]));v=float(np.median(ys[bottom]));base=ray_at(u,v,0)
            # Upright primitive height is constrained by the observed upper silhouette.
            top=int(np.percentile(ys,2));ray=np.array([(u-w/2)/f,(top-h/2)/f,1.])@basis
            distance=np.linalg.norm(base[:2]-eye[:2])/max(np.linalg.norm(ray[:2]),1e-6)
            height=float(np.clip((eye+distance*ray)[2],.01,.8))
            width=float(np.clip(np.median(xyz[:,:,2][mask])*(np.percentile(xs,98)-np.percentile(xs,2))/f*scale,.008,.5))
            # Thickness is unobservable from a frontal silhouette: explicit category prior.
            thin='domino' in o['label'] or height/width>1.8
            size=[width,max(.006,width*(.3 if thin else .85)),height];center=base.copy();center[2]=height/2
            sample=world_points[::max(1,len(world_points)//1500)];_,_,vh=np.linalg.svd(sample-sample.mean(0),full_matrices=False);normal=vh[-1,:2]
            if np.linalg.norm(normal)<.1:normal=eye[:2]-base[:2]
            yaw=float(np.arctan2(normal[1],normal[0])-np.pi/2);shape='box';mass=550*float(np.prod(size))
        if min(size)<.003 or max(size)>.8:
            rejected.append(dict(label=o['label'],reason='unreliable primitive scale'));continue
        index=len(objects);crop=np.array(rgb);x1,y1,x2,y2=map(int,o['box']);x1=max(0,x1);y1=max(0,y1);x2=min(w,x2);y2=min(h,y2)
        crop[~mask]=np.clip(color,0,255).astype(np.uint8)
        Image.fromarray(crop[y1:y2,x1:x2]).save(root/'assets'/f'object_{index:02}.jpg',quality=95)
        Image.fromarray(mask.astype(np.uint8)*255).save(root/'assets'/f'mask_{index:02}.png')
        visible=rgb[mask];value=visible.max(1);bright=visible[(value>=np.percentile(value,60))&(value<=np.percentile(value,85))]
        appearance_color=np.median(bright if len(bright) else visible,axis=0).astype(int).tolist()
        objects.append(dict(id=f'object_{index:02}',shape=shape,label=o['label'],score=o['score'],position=center.tolist(),
            size=list(map(float,size)),radius=float(size[0]/2) if shape=='sphere' else None,yaw=yaw,
            color_rgb=np.clip(color,0,255).astype(int).tolist(),mass=float(np.clip(mass,.008,3)),
            source_box_px=o['box'],support_occluded=o.get('support_occluded',False),observed_top_px=[float(np.median(xs[ys<=np.percentile(ys,3)])),float(np.percentile(ys,2))],source_crop=f'assets/object_{index:02}.jpg',source_mask=f'assets/mask_{index:02}.png',
            inferred_back_color_rgb=appearance_color,contact='support_plane',
            uncertainty=['Unknown absolute scale and physical parameters']+(['Box yaw from relative-depth surface; hidden thickness prior'] if shape=='box' else [])))
    if not objects:raise ValueError('No trustworthy object/support intersections')
    contact_diagnostics=refine_contacts(objects)
    support_color=np.median(rgb[support],axis=0).astype(int).tolist()
    world=dict(schema='viewforce.automatic_rigid.v1',source_image='assets/original.jpg',objects=objects,
        camera=dict(position=eye.tolist(),target=((np.array([0,0,1])-origin)@basis*scale).tolist(),focal_px=f,image_size=[w,h],
                    right=basis[0].tolist(),down=basis[1].tolist(),forward=basis[2].tolist()),
        support=dict(color_rgb=support_color,plane_z=0,diagnostic=plane),automation=dict(manual_positions=False,manual_masks=False,per_image_constants=False),
        assumptions=dict(scale='One shared canonical object-span prior, not metric recovery',relative_depth_affine='Positive inverse-depth normalization',
                         supported_domain='Visible balls and upright rigid block-like objects on one support surface',hidden_geometry='Primitive shape priors',box_orientation='Relative-depth surface PCA'),
        rejected=rejected,status='AUTOMATIC_PROXY_REQUIRES_REVIEW',config=config,contact_diagnostics=contact_diagnostics,
        limits=['Not arbitrary-photo full reconstruction','No automatic suspension, articulated joints, liquids or cloth',
                'Grounding assumes one support surface; stacked/occluded objects can be misplaced',
                'No guarantee of photorealism or real-world physical trajectories'])
    if config.get('retain_surfaces'):
        from .planar_surfaces import build_surfaces
        world['surfaces'],world['surface_failures']=build_surfaces(rgb,observations,world,root)
    return world


class Perception:
    def __init__(self,models,device='cpu',tiles=True):
        import torch
        from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection,Sam2Processor,Sam2Model,AutoImageProcessor,AutoModelForDepthEstimation
        torch.set_num_threads(4);self.torch=torch;self.device=device;self.tiles=tiles;models=Path(models)
        self.dp=AutoProcessor.from_pretrained(models/'grounding-dino-tiny',local_files_only=True)
        self.det=AutoModelForZeroShotObjectDetection.from_pretrained(models/'grounding-dino-tiny',local_files_only=True).to(device).eval()
        self.sp=Sam2Processor.from_pretrained(models/'sam2-tiny',local_files_only=True)
        self.sam=Sam2Model.from_pretrained(models/'sam2-tiny',local_files_only=True).to(device).eval()
        name=models/'depth-anything-v2-small' if (models/'depth-anything-v2-small/config.json').exists() else 'depth-anything/Depth-Anything-V2-Small-hf'
        self.zp=AutoImageProcessor.from_pretrained(name,local_files_only=True)
        self.depth=AutoModelForDepthEstimation.from_pretrained(name,local_files_only=True).to(device).eval()

    def infer(self,image,out,config=CONFIG):
        torch=self.torch;out=Path(out);(out/'assets').mkdir(parents=True,exist_ok=True)
        im=ImageOps.exif_transpose(Image.open(image)).convert('RGB');im.thumbnail((1280,1280));w,h=im.size;rgb=np.array(im);start=time.perf_counter()
        detections=[];windows=[(0,0,w,h)]
        if self.tiles:
            grid=int(config.get('tile_grid',2));fraction=min(1.,1/grid+config['tile_overlap']);tw=int(w*fraction);th=int(h*fraction)
            windows += [(int(x),int(y),int(x)+tw,int(y)+th) for x in np.linspace(0,w-tw,grid) for y in np.linspace(0,h-th,grid)]
        with torch.inference_mode():
            jobs=[(prompt,wi,window) for prompt in config.get('detection_prompts',[config['prompt']]) for wi,window in enumerate(windows) if wi==0 or not any(t in prompt for t in ['board','table. floor'])]
            for prompt,wi,(x,y,x2,y2) in jobs:
                crop=im.crop((x,y,x2,y2));inputs=self.dp(images=crop,text=prompt,return_tensors='pt').to(self.device)
                pred=self.det(**inputs);r=self.dp.post_process_grounded_object_detection(pred,inputs.input_ids,threshold=config['threshold'],text_threshold=config['text_threshold'],target_sizes=[crop.size[::-1]])[0]
                for box,score,label in zip(r['boxes'].cpu().tolist(),r['scores'].cpu().tolist(),r['text_labels']):
                    kind=category(label)
                    if kind is None or (wi and kind=='support'):continue
                    b=[box[0]+x,box[1]+y,box[2]+x,box[3]+y]
                    if min(b[2]-b[0],b[3]-b[1])<7:continue
                    if wi and (box[0]<2 or box[1]<2 or box[2]>crop.width-2 or box[3]>crop.height-2):continue
                    detections.append(dict(box=b,score=float(score),label=label,kind=kind))
            detections=nms(detections,config.get('nms_iou',.4))[:config.get('max_candidates',70)]
            if not detections:raise ValueError('No supported objects detected')
            sam_inputs=self.sp(images=im,input_boxes=[[d['box'] for d in detections]],return_tensors='pt').to(self.device)
            pred=self.sam(**sam_inputs,multimask_output=False)
            masks=self.sp.post_process_masks(pred.pred_masks.cpu(),sam_inputs['original_sizes'].cpu())[0].numpy()
            observations=[]
            for d,mask in zip(detections,masks):observations.append(dict(d,mask=mask.squeeze().astype(bool)))
            zinput=self.zp(images=im,return_tensors='pt').to(self.device);z=self.depth(**zinput).predicted_depth
            z=torch.nn.functional.interpolate(z[:,None],(h,w),mode='bicubic',align_corners=False)[0,0].cpu().numpy()
        # Save perception independently: no geometry tuning needs to rerun frozen models.
        np.savez_compressed(out/'perception.npz',depth=z,masks=np.array([o['mask'] for o in observations]))
        (out/'observations.json').write_text(json.dumps(detections,indent=2));Image.fromarray(rgb).save(out/'assets/original.jpg',quality=95)
        overlay=rgb.copy()
        for i,o in enumerate(observations):
            if o['kind']=='support':continue
            x1,y1,x2,y2=map(round,o['box']);cv2.rectangle(overlay,(x1,y1),(x2,y2),(255,140,20),2);cv2.putText(overlay,f'{i}:{o["label"]}',(x1,max(12,y1)),cv2.FONT_HERSHEY_SIMPLEX,.4,(255,140,20),1)
        Image.fromarray(overlay).save(out/'assets/detections.jpg',quality=95)
        world=compile_world(rgb,z,observations,out,config);world.update(source_sha256=hashlib.sha256(Path(image).read_bytes()).hexdigest(),
            algorithm_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),elapsed_seconds=time.perf_counter()-start,
            models=['IDEA-Research/grounding-dino-tiny','facebook/sam2.1-hiera-tiny','depth-anything/Depth-Anything-V2-Small-hf'])
        (out/'world.json').write_text(json.dumps(world,indent=2));return world


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--models',type=Path,default=Path('models'));p.add_argument('--device',default='cpu');p.add_argument('--no-tiles',action='store_true');args=p.parse_args()
    try:
        result=Perception(args.models,args.device,not args.no_tiles).infer(args.image,args.out)
        print(json.dumps(dict(objects=len(result['objects']),elapsed_seconds=result['elapsed_seconds'],status=result['status'])))
    except Exception as error:
        args.out.mkdir(parents=True,exist_ok=True);(args.out/'FAILED.json').write_text(json.dumps(dict(error=str(error),image=str(args.image)),indent=2));raise
