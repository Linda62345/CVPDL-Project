"""Joint repeated rigid reconstruction. No reference-world or per-photo coordinates.

The camera/nominal metric scale remain ambiguous from one image. Assembly contact
and hidden thickness are explicit priors, not measured physics or hidden truth.
"""
import copy
import numpy as np
import cv2
from scipy.optimize import least_squares
from scipy.sparse.csgraph import minimum_spanning_tree, shortest_path, connected_components
from scipy.spatial.transform import Rotation


def path_graph(points,height,ball_pixels=None,feet_pixels=None):
    """MST diameter paths avoid the nearest-neighbor walk's interior start/branches."""
    n=len(points)
    if n==0:return [],np.empty(0),dict(branches=[])
    delta=points[:,None,:2]-points[None,:,:2];dist=np.linalg.norm(delta,axis=-1)
    graph=np.where((dist>1e-9)&(dist<height*1.35),dist,0)
    tree=minimum_spanning_tree(graph).toarray();tree=tree+tree.T
    branches=np.flatnonzero((tree>0).sum(1)>2).tolist();remaining=set(range(n));paths=[]
    starts=np.arange(n,dtype=float)
    if ball_pixels is not None and len(ball_pixels) and feet_pixels is not None:
        starts=np.linalg.norm(np.array(feet_pixels)[:,None]-np.array(ball_pixels)[None],axis=-1).min(1)
    while remaining:
        ids=np.array(sorted(remaining));g=tree[np.ix_(ids,ids)];count,labels=connected_components(g,directed=False)
        # Largest component first; disconnected/branch pieces are never invented or discarded.
        component=max([ids[labels==k] for k in range(count)],key=len)
        if len(component)==1:path=component.tolist()
        else:
            d,pred=shortest_path(tree[np.ix_(component,component)],directed=False,return_predecessors=True)
            a,b=np.unravel_index(np.argmax(np.where(np.isfinite(d),d,-1)),d.shape);path=[int(b)];j=b
            while j!=a:j=int(pred[a,j]);path.append(j)
            path=[int(component[j]) for j in path]
            if starts[path[-1]]<starts[path[0]]:path.reverse()
        paths.append(path);remaining.difference_update(path)
    yaw=np.zeros(n)
    for path in paths:
        for k,i in enumerate(path):
            if len(path)<2:continue
            a=points[path[max(0,k-1)],:2];b=points[path[min(len(path)-1,k+1)],:2];d=b-a;yaw[i]=np.arctan2(d[1],d[0])-np.pi/2
    return paths,yaw,dict(branches=branches,components=len(paths),method='MST diameter paths, endpoint oriented toward observed balls; branch leftovers retained')


def signed_overlap(centers,angles,sizes,pairs):
    """Minimum SAT overlap of 2D oriented rectangles; negative means separated."""
    i,j=pairs[:,0],pairs[:,1];ai,aj=angles[i],angles[j]
    axes=np.stack([np.c_[np.cos(ai),np.sin(ai)],np.c_[-np.sin(ai),np.cos(ai)],np.c_[np.cos(aj),np.sin(aj)],np.c_[-np.sin(aj),np.cos(aj)]],axis=1)
    delta=centers[j]-centers[i];values=[]
    for idx in [i,j]:
        x=np.c_[np.cos(angles[idx]),np.sin(angles[idx])];y=np.c_[-np.sin(angles[idx]),np.cos(angles[idx])]
        values.append(abs(np.einsum('pkd,pd->pk',axes,x))*sizes[idx,0,None]/2+abs(np.einsum('pkd,pd->pk',axes,y))*sizes[idx,1,None]/2)
    return (values[0]+values[1]-abs(np.einsum('pkd,pd->pk',axes,delta))).min(1)


def observed_outline(o,count=8):
    contours,_=cv2.findContours(o['mask'].astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    contour=max(contours,key=cv2.contourArea)[:,0,:];return contour[np.linspace(0,len(contour)-1,count).astype(int)].astype(float)


def coverage_residual(uv,points):
    # A visible mask must be covered; missing hidden pixels are not penalized as background.
    hull=cv2.convexHull(np.ascontiguousarray(uv,dtype='float32'))[:,0,:].astype(float)
    edge=np.roll(hull,-1,axis=0)-hull;normal=np.c_[edge[:,1],-edge[:,0]];normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-8)
    return np.maximum(((points[:,None]-hull[None])*normal[None]).sum(-1).max(1),0)


def refine_chain(observations,camera,positions,yaw,size,ball_pixels=None):
    from .structured_dominos import project,make_camera,SIGNS,mask_features
    n=len(observations);H=size[2];initial=positions.copy();bbox=np.array([o['box'] for o in observations]);ph=np.maximum(bbox[:,3]-bbox[:,1],20)
    occluded=np.array([o.get('amodal_completion',False) for o in observations]);feet=[mask_features(o)[0] for o in observations]
    paths,tangent,graph=path_graph(positions,H,ball_pixels,feet);edges=np.array([(a,b) for path in paths for a,b in zip(path,path[1:])],dtype=int).reshape(-1,2)
    pairs=np.array([(i,j) for i in range(n) for j in range(i) if np.linalg.norm(initial[i,:2]-initial[j,:2])<H*1.5],dtype=int).reshape(-1,2)
    outlines=[observed_outline(o) for o in observations];th=np.arcsin(-camera['forward'][2]);ratio=camera['position'][2]/H;f=camera['focal_px'];w,h=camera['image_size']
    def decode(x):
        c=make_camera(x[0],x[1],H,x[2],w,h);roll=x[3];right=np.array(c['right']);down=np.array(c['down']);c['right']=(right*np.cos(roll)+down*np.sin(roll)).tolist();c['down']=(-right*np.sin(roll)+down*np.cos(roll)).tolist()
        p=initial.copy();p[:,:2]+=x[4:4+2*n].reshape(n,2)*H
        return c,p,x[4+2*n:],size
    def residual(x):
        c,p,a,sz=decode(x);co,si=np.cos(a),np.sin(a);v=SIGNS[None]*sz/2
        vertices=np.stack([v[:,:,0]*co[:,None]-v[:,:,1]*si[:,None],v[:,:,0]*si[:,None]+v[:,:,1]*co[:,None],np.broadcast_to(v[:,:,2],(n,8))],-1)+p[:,None]
        uv=project(vertices,c);pred=np.c_[uv.min(1),uv.max(1)];r=(pred-bbox)/ph[:,None];r[occluded,:2]=np.maximum(r[occluded,:2],0);r[occluded,2:]=np.minimum(r[occluded,2:],0)
        coverage=np.concatenate([coverage_residual(v,o)/scale for v,o,scale in zip(uv,outlines,ph)])
        position=x[4:4+2*n].reshape(n,2)*np.where(occluded,.10,.24)[:,None]
        overlap=np.maximum(signed_overlap(p[:,:2],a,np.tile(sz[:2],(n,1)),pairs),0)/H if len(pairs) else []
        alignment=[]
        if len(edges):
            d=p[edges[:,1],:2]-p[edges[:,0],:2];direction=np.arctan2(d[:,1],d[:,0])-np.pi/2
            alignment=.65*np.sin(2*(a[edges[:,0]]-direction))
        curvature=[]
        for path in paths:
            if len(path)>2:
                for k in range(1,len(path)-1):
                    i,j,l=path[k-1:k+2];strength=.18 if occluded[j] else .025;curvature.extend(strength*(p[i,:2]-2*p[j,:2]+p[l,:2])/H)
        return np.r_[curvature,r.ravel(),coverage*.6,position.ravel(),.45*np.sin(2*(a-tangent)),alignment,np.array(overlap)*2,[(x[0]-th)*1.5,(x[1]/ratio-1)*.8,(x[2]/f-1)*.8,x[3]*2]]
    x=np.r_[th,ratio,f,0,np.zeros(n*2),tangent];bounds=np.repeat(np.where(occluded,.45,.25),2)
    lower=np.r_[max(.07,th-.07),ratio*.85,f*.85,-.10,-bounds,tangent-np.pi*.28];upper=np.r_[min(.95,th+.07),ratio*1.15,f*1.15,.10,bounds,tangent+np.pi*.28]
    before=residual(x);fit=least_squares(residual,x,bounds=(lower,upper),loss='soft_l1',f_scale=.06,max_nfev=100,x_scale='jac',diff_step=1e-4)
    c,p,a,sz=decode(fit.x)
    report=dict(method='Joint camera, XY, yaw and visible-outline coverage with shared dimensions and oriented contact',success=bool(fit.success),evaluations=fit.nfev,cost_before=float(np.mean(before**2)),cost_after=float(np.mean(residual(fit.x)**2)),max_position_correction_m=float(np.max(np.linalg.norm(p[:,:2]-initial[:,:2],axis=1))),paths=paths,graph=graph,occluded_count=int(occluded.sum()),camera_roll_deg=float(np.degrees(fit.x[3])),fitted_focal_px=float(fit.x[2]),nominal_scale_prior=True,weights=dict(outline=.6,position_complete=.24,position_occluded=.10,tangent=.45,outgoing=.65,penetration=2,occluded_curvature=.18))
    return c,p,a,sz,report


def unique_arch_members(arch):
    a=dict(arch);selected=[];rejected=[];median=np.median([o['mask'].sum() for o in arch['members']])
    for o in sorted(arch['members'],key=lambda x:-x['score']):
        area=o['mask'].sum()
        if area<median*.3:rejected.append(dict(box=o['box'],reason='Small contained structure fragment'));continue
        if any((o['mask']&q['mask']).sum()/max(min(area,q['mask'].sum()),1)>.72 for q in selected):rejected.append(dict(box=o['box'],reason='Duplicate structure member after whole-mask clipping'));continue
        selected.append(o)
    a['members']=selected;return a,rejected


def refine_arch(arch,camera,standing_size,rgb,root,initializer):
    from .structured_dominos import project,box_vertices,rectified_face,ground
    if arch is None:return [],dict(status='NOT_DETECTED')
    arch,rejected=unique_arch_members(arch);initial,base=initializer(arch,camera,standing_size[1],rgb,root)
    if len(initial)!=len(arch['members']):return initial,dict(base,joint_status='SKIPPED_INVALID_INITIAL_PARTS',rejections=rejected)
    feet=ground(arch['feet'],camera);X=feet[1]-feet[0];X[2]=0;X/=np.linalg.norm(X);Z=np.array([0.,0,1.]);Y=np.cross(Z,X);center=feet.mean(0);B=np.stack([X,Y,Z],1)
    params=[];lengths=[];widths=[]
    for o in initial:
        R=Rotation.from_quat(o['quaternion']).as_matrix();sz=np.array(o['size']);axis=R[:,2] if sz[2]>=sz[0] else R[:,0];phi=np.arctan2(axis@X,axis@Z);p=np.array(o['position'])-center
        params.append([p@X,p@Z,phi]);lengths.append(max(sz[0],sz[2]));widths.append(min(sz[0],sz[2]))
    params=np.array(params);n=len(params);common=np.array([np.median(widths),np.median(lengths)]);common=np.maximum(common,[standing_size[0]*.65,standing_size[2]*.65]);D=max(standing_size[1],common[0]*.5)
    # Faces share a cross-section and length. Hidden extrusion uses an explicit common prior.
    bbox=np.array([o['box'] for o in arch['members']]);ph=np.maximum(bbox[:,3]-bbox[:,1],20);outlines=[observed_outline(o) for o in arch['members']]
    pairs=np.array([(i,j) for i in range(n) for j in range(i)],dtype=int)
    overlaps=signed_overlap(params[:,:2],-params[:,2],np.tile(common,(n,1)),pairs)
    g=np.zeros((n,n))
    for (i,j),v in zip(pairs,overlaps):g[i,j]=g[j,i]=max(-v,0)+np.linalg.norm(params[i,:2]-params[j,:2])*.02+1e-7
    tree=minimum_spanning_tree(g).toarray();edges=np.array([(i,j) for i,j in zip(*np.nonzero(tree)) if g[i,j]<common[1]*.6],dtype=int).reshape(-1,2)
    ground_ids=np.flatnonzero(params[:,1]-np.array(lengths)/2<common[1]*.18)
    def decode(x):
        sizes=common*np.exp(x[-2:]);p=params.copy();p[:,:2]+=x[:n*2].reshape(n,2)*common[1];p[:,2]+=x[n*2:n*3]
        objects=[]
        for i,(u,z,phi) in enumerate(p):
            R=B@Rotation.from_euler('y',phi).as_matrix();objects.append(dict(initial[i],position=(center+X*u+Z*z).tolist(),size=[float(sizes[0]),float(D),float(sizes[1])],quaternion=Rotation.from_matrix(R).as_quat().tolist()))
        return objects,p,sizes
    def residual(x):
        objects,p,sz=decode(x);uv=np.array([project(box_vertices(o['position'],o['size'],yaw=o.get('yaw',0),quaternion=o.get('quaternion')),camera) for o in objects]);pred=np.c_[uv.min(1),uv.max(1)];r=(pred-bbox)/ph[:,None]
        cover=np.concatenate([coverage_residual(v,o)/scale for v,o,scale in zip(uv,outlines,ph)])
        overlap=signed_overlap(p[:,:2],-p[:,2],np.tile(sz,(n,1)),pairs)
        # Axis-Z orientation phi corresponds to rotation of the XY analogue by -phi.
        contact=signed_overlap(p[:,:2],-p[:,2],np.tile(sz,(n,1)),edges) if len(edges) else np.array([])
        bottom=p[:,1]-(abs(np.sin(p[:,2]))*sz[0]+abs(np.cos(p[:,2]))*sz[1])/2
        return np.r_[r.ravel(),cover*.5,x[:n*2]*.12,x[n*2:n*3]*.10,x[-2:]*.4,np.maximum(overlap,0)/common[1]*.7,contact/common[1]*1.5,np.minimum(bottom,0)/common[1]*2,bottom[ground_ids]/common[1]*.7]
    x=np.zeros(n*3+2);fit=least_squares(residual,x,bounds=(np.r_[np.full(n*2,-.35),np.full(n,-.5),[-.25,-.25]],np.r_[np.full(n*2,.35),np.full(n,.5),[.25,.25]]),loss='soft_l1',f_scale=.07,max_nfev=120,diff_step=1e-4,x_scale='jac')
    objects,p,sz=decode(fit.x)
    for obj,member in zip(objects,arch['members']):
        path,color,quad=rectified_face(rgb,obj,camera,member['mask'],root,obj['id']);obj.update(source_crop=path,color_rgb=color,source_face_quad_px=quad,provenance='Automatic deduplicated assembly; joint shared box dimensions, poses, support and contact graph; fixed collider')
    overlaps_after=signed_overlap(p[:,:2],-p[:,2],np.tile(sz,(n,1)),edges) if len(edges) else np.array([])
    return objects,dict(base,status='JOINT_STATIC_ASSEMBLY',parts=n,rejections=rejected,shared_size_m=[float(sz[0]),float(D),float(sz[1])],contact_edges=edges.tolist(),contact_gap_max_m=float(np.max(np.abs(overlaps_after))) if len(edges) else None,cost_before=float(np.mean(residual(x)**2)),cost_after=float(np.mean(residual(fit.x)**2)),success=bool(fit.success),evaluations=fit.nfev,geometry='Joint oriented 3D boxes with shared dimensions; fixed common hidden extrusion prior',dynamic_collapse=False)


def remove_repeated_parts(observations,positions,size):
    """Reject overlapping full/partial hypotheses, not neighboring real pieces."""
    keep=[];rejected=[]
    order=sorted(range(len(observations)),key=lambda i:(observations[i].get('amodal_completion',False),-observations[i]['score']))
    for i in order:
        duplicate=None
        for j in keep:
            partial=observations[i].get('amodal_completion',False) or observations[j].get('amodal_completion',False)
            a=observations[i]['mask'];b=observations[j]['mask'];ratio=(a&b).sum()/max(min(a.sum(),b.sum()),1)
            ba=np.array(observations[i]['box']);bb=np.array(observations[j]['box']);inter=np.maximum(np.minimum(ba[2:],bb[2:])-np.maximum(ba[:2],bb[:2]),0).prod();box_overlap=inter/max(min(np.prod(ba[2:]-ba[:2]),np.prod(bb[2:]-bb[:2])),1)
            union_box=np.maximum(ba[2:],bb[2:])-np.minimum(ba[:2],bb[:2]);iou_box=inter/max(float(union_box.prod()),1)
            if (partial or iou_box>.80) and np.linalg.norm(positions[i,:2]-positions[j,:2])<size[1]*.85 and (ratio>.15 or box_overlap>.5):duplicate=j;break
        if duplicate is None:keep.append(i)
        else:rejected.append(dict(box=observations[i]['box'],kept_box=observations[duplicate]['box'],reason='Partial and full hypotheses occupy the same repeated-rigid footprint'))
    keep.sort();return keep,rejected


def arch_union(objects,camera,shape):
    from .structured_dominos import box_vertices,project
    mask=np.zeros(shape,'uint8')
    for o in objects:
        uv=project(box_vertices(o['position'],o['size'],yaw=o.get('yaw',0),quaternion=o.get('quaternion')),camera)
        if not np.isfinite(uv).all():continue
        hull=cv2.convexHull(np.rint(uv).astype('int32'));cv2.fillConvexPoly(mask,hull,1)
    return mask.astype(bool)


def arch_support_report(objects):
    from .structured_dominos import box_vertices
    boxes=[box_vertices(o['position'],o['size'],yaw=o.get('yaw',0),quaternion=o.get('quaternion')) for o in objects];unsupported=[]
    for i,v in enumerate(boxes):
        lo=v.min(0);hi=v.max(0)
        if lo[2]<.0015:continue
        support=False
        for j,q in enumerate(boxes):
            if i==j:continue
            a=q.min(0);b=q.max(0)
            if abs(lo[2]-b[2])<.002 and np.all(np.minimum(hi[:2],b[:2])-np.maximum(lo[:2],a[:2])>.001):support=True;break
        if not support:unsupported.append(i)
    return dict(unsupported_parts=unsupported,parts=len(objects),criterion='Vertical support overlap on fixed boxes; not a static-equilibrium proof')


def stack_arch_candidates(arch,camera,standing_size,rgb,root):
    """Whole-mask stair-stack hypotheses, count and position inferred from silhouette.

    This family is deliberately fixed, like the accepted decorative reference.
    It is an alternative to pretending every noisy instance is a reliable block.
    """
    from .structured_dominos import ground,rays,rectified_face
    mask=arch.get('semantic_mask',arch.get('component'));yy,xx=np.nonzero(mask);feet=ground(arch['feet'],camera);X=feet[1]-feet[0];X[2]=0;X/=np.linalg.norm(X);Z=np.array([0.,0,1.]);Y=np.cross(Z,X);origin=feet.mean(0);eye=np.array(camera['position']);d=rays(np.c_[xx,yy],camera);t=((origin-eye)@Y)/(d@Y);p=eye+d*t[:,None];u=(p-origin)@X;z=p[:,2]
    positive=z>0;u=u[positive];z=z[positive];height=float(np.percentile(z,99));R=np.stack([X,Y,Z],1);quat=Rotation.from_matrix(R).as_quat().tolist()
    # Cross-section estimate from segmented member geometry, not image-specific layer counts.
    default_step=standing_size[2]*.40;layers=int(np.clip(round(height/default_step),3,12));candidates=[]
    for N in sorted(set([max(3,layers-1),layers,min(12,layers+1)])):
        dz=height/N;objects=[];previous=[];valid=True
        for row in range(N):
            use=(z>=row*dz)&(z<(row+1)*dz)
            if use.sum()<8:valid=False;break
            intervals=[]
            if row==N-1:intervals=[(float(np.percentile(u[use],1)),float(np.percentile(u[use],99)))]
            else:
                for side in [u<0,u>=0]:
                    v=u[use&side]
                    if len(v)>5:intervals.append((float(np.percentile(v,3)),float(np.percentile(v,97))))
            current=[]
            for a,b in intervals:
                # Every inferred course overlaps its predecessor; cap bridges the two sides.
                width=b-a
                if width<standing_size[0]*.35:continue
                if row>0 and row<N-1 and previous:
                    near=min(previous,key=lambda v:abs((v[0]+v[1])/2-(a+b)/2));overlap=min(b,near[1])-max(a,near[0])
                    if overlap<width*.2:
                        shift=np.clip((near[0]+near[1]-a-b)/2,-width*.3,width*.3);a+=shift;b+=shift
                count=max(1,int(round((b-a)/(standing_size[0]*1.25))))
                if row==N-1:count=1
                if row>0 and previous:
                    spans=[(a+(b-a)*c/count,a+(b-a)*(c+1)/count) for c in range(count)]
                    if any(not any(min(hi,v[1])-max(lo,v[0])>.001 for v in previous) for lo,hi in spans):count=1
                for col in range(count):
                    lo=a+(b-a)*col/count;hi=a+(b-a)*(col+1)/count
                    objects.append(dict(id=f'arch_stack_{row:02}_{len(objects):02}',size=[float(hi-lo),float(standing_size[1]*1.8),float(dz)],position=(origin+X*((lo+hi)/2)+Z*((row+.5)*dz)).tolist(),quaternion=quat,collision=True,color_rgb=[190,180,130],repeat_observed_back=True,provenance='Whole semantic mask stair-stack hypothesis; inferred layers and widths; fixed support assembly'))
                current.append((a,b))
            previous=current
        if not valid:continue
        projected=arch_union(objects,camera,mask.shape);iou=float((projected&mask).sum()/max((projected|mask).sum(),1));support=arch_support_report(objects);score=1-iou+.04*len(support['unsupported_parts'])+.0015*len(objects)
        candidates.append((score,objects,dict(family='silhouette_stair_stack',layers=N,mask_iou=iou,support=support,selection_score=score,shared_course_height_m=dz)))
    return candidates


def choose_arch(arch,camera,standing_size,rgb,root,initializer):
    from .structured_dominos import rectified_face
    objects,report=refine_arch(arch,camera,standing_size,rgb,root,initializer)
    if arch is None:return objects,report
    mask=arch.get('semantic_mask',arch.get('component'));projected=arch_union(objects,camera,mask.shape);iou=float((projected&mask).sum()/max((projected|mask).sum(),1));support=arch_support_report(objects)
    base=dict(family='individual_joint_boxes',mask_iou=iou,support=support,selection_score=1-iou+.04*len(support['unsupported_parts'])+.0015*len(objects))
    candidates=[(base['selection_score'],objects,base)]+stack_arch_candidates(arch,camera,standing_size,rgb,root)
    supported=[c for c in candidates if not c[2]['support']['unsupported_parts']]
    score,chosen,meta=min(supported or candidates,key=lambda x:x[0]);report.update(status='AUTOMATIC_FIXED_ASSEMBLY_SELECTION',parts=len(chosen),selected=meta,candidates=[c[2] for c in candidates],hidden_depth='Common inferred extrusion; no hidden-view evidence',dynamic_collapse=False)
    for o in chosen:
        path,color,quad=rectified_face(rgb,o,camera,mask,root,o['id']);o.update(source_crop=path,color_rgb=color,source_face_quad_px=quad)
    return chosen,report
