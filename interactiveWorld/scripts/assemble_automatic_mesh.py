"""Automatic mesh poses, shared scale, support grounding and bounded colliders."""
import argparse
import json
from pathlib import Path
import sys


def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--world',type=Path,required=True);p.add_argument('--assets',type=Path,required=True);p.add_argument('--deps',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    sys.path[:0]=[str(a.deps),str(a.repo)]
    import numpy as np
    import torch
    import trimesh
    import coacd
    from sam3d_objects.utils.visualization import SceneVisualizer
    from reduce_automatic_colliders import reduce_part
    world=json.loads(a.world.read_text());basis=np.array([world['camera'][k] for k in ['right','down','forward']]);(a.out/'assets').mkdir(parents=True,exist_ok=True)
    jobs=[];records=[];config=world.get('config',{})
    for obj in world['objects']:
        folder=a.assets/obj['id']
        if not (folder/'asset.glb').exists():records.append(dict(object=obj['id'],status='MISSING_SHAPE_ASSET'));continue
        meta=json.loads((folder/'metadata.json').read_text())['transforms'];mesh=trimesh.load(folder/'asset.glb',force='mesh',process=False)
        vertices=np.asarray(mesh.vertices)@np.array([[1,0,0],[0,0,1],[0,-1,0]])
        result=SceneVisualizer.object_pointcloud(torch.tensor(vertices,dtype=torch.float32)[None],torch.tensor(meta['rotation']),torch.tensor(meta['translation']),torch.tensor(meta['scale'])).points_list()[0].numpy()
        result=(result-np.array(meta['translation'])[0])*np.array([-1,-1,1]);result=result@basis
        lo,hi=np.percentile(result,[.2,99.8],axis=0);ratio=obj['size'][2]/max(hi[2]-lo[2],1e-6);jobs.append((obj,mesh,result,lo,hi,ratio))
    reliable=[j[-1] for j in jobs if not j[0].get('support_occluded')];shared=float(np.median(reliable or [j[-1] for j in jobs])) if jobs else 1.
    for obj,mesh,result,lo,hi,ratio in jobs:
        scale=shared if config.get('shared_shape_scale') else ratio;result=(result-(lo+hi)/2)*scale;upright=0.
        if config.get('shared_shape_scale') and np.ptp(result,axis=0)[2]>max(np.ptp(result,axis=0)[:2])*1.25:
            _,_,vh=np.linalg.svd(result[::max(1,len(result)//5000)],full_matrices=False);axis=vh[0];axis=axis if axis[2]>=0 else -axis
            upright=float(np.degrees(np.arccos(np.clip(axis[2],-1,1))))
            if upright<25:result=result@trimesh.geometry.align_vectors(axis,[0,0,1])[:3,:3].T
            else:upright=0.
        if config.get('shared_shape_scale'):
            minimum=result[:,2].min();height=np.ptp(result[:,2]);result[result[:,2]<minimum+.02*height,2]=minimum
        tolerance=max(np.ptp(result,axis=0))/100;grid=np.floor(result/tolerance).astype(int);_,inverse=np.unique(grid,axis=0,return_inverse=True);n=inverse.max()+1;counts=np.bincount(inverse)
        merged=np.stack([np.bincount(inverse,weights=result[:,k])/counts for k in range(3)],axis=1);colors=np.asarray(mesh.visual.vertex_colors);merged_colors=np.stack([np.bincount(inverse,weights=colors[:,k])/counts for k in range(4)],axis=1).astype(np.uint8)
        faces=inverse[np.asarray(mesh.faces)];faces=faces[(faces[:,0]!=faces[:,1])&(faces[:,1]!=faces[:,2])&(faces[:,0]!=faces[:,2])];mesh=trimesh.Trimesh(merged,faces,vertex_colors=merged_colors,process=True)
        bounds=mesh.bounds;extent=bounds[1]-bounds[0];mesh.vertices-=(bounds[0]+bounds[1])/2
        filename=f'assets/{obj["id"]}.glb';mesh.export(a.out/filename)
        if config.get('collision_mode')=='single_convex':
            part,proxy=reduce_part(dict(vertices=mesh.vertices.tolist(),faces=[]),48);parts=[part]
            com=trimesh.convex.convex_hull(mesh.vertices).center_mass;obj['center_of_mass_local']=com.tolist()
        else:
            raw=coacd.run_coacd(coacd.Mesh(np.asarray(mesh.vertices),np.asarray(mesh.faces)),threshold=.08,max_convex_hull=8,mcts_iterations=20,mcts_max_depth=10,resolution=1000,max_ch_vertex=48,decimate=True,seed=47)
            parts=[dict(vertices=v.tolist(),faces=f.tolist()) for v,f in raw];proxy=None
        obj.update(shape='mesh',mesh_asset=filename,size=extent.tolist(),yaw=0,collision_parts=parts,geometry_provenance='Automatic instance mask -> SAM3D pose -> common support frame -> bounded convex proxy')
        obj['position'][2]=float(extent[2]/2)
        if obj.get('support_occluded') and obj.get('observed_top_px') and config.get('shared_shape_scale'):
            cam=world['camera'];eye=np.array(cam['position']);u,v=obj['observed_top_px'];w,h=cam['image_size'];ray=np.array([(u-w/2)/cam['focal_px'],(v-h/2)/cam['focal_px'],1.])@basis
            t=(extent[2]-eye[2])/ray[2]
            if t>0:
                top=mesh.vertices[mesh.vertices[:,2]>=mesh.vertices[:,2].max()-extent[2]*.03];obj['position'][:2]=(eye+t*ray-np.r_[np.mean(top[:,:2],axis=0),0])[:2].tolist()
        records.append(dict(object=obj['id'],vertices=len(mesh.vertices),faces=len(mesh.faces),convex_parts=len(parts),uniform_scale=scale,shared_scale_enabled=bool(config.get('shared_shape_scale')),upright_correction_degrees=upright,collision_proxy=proxy))
    world['shape_backend']='SAM3D automatic masks';world['mesh_assembly']=records;world['shared_shape_scale']=shared if config.get('shared_shape_scale') else None
    (a.out/'world.json').write_text(json.dumps(world,indent=2));print(json.dumps(records),flush=True)


if __name__=='__main__':main()
