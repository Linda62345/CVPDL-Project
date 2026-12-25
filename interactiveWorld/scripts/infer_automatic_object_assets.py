"""Optional SAM3D shape backend. Every mask must come from frozen automatic perception."""
import argparse
import json
import os
from pathlib import Path
import sys
import time


def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--batch',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.repo=a.repo.resolve();a.batch=a.batch.resolve();a.out=a.out.resolve()
    import numpy as np
    import torch
    from PIL import Image
    os.chdir(a.repo);sys.path.insert(0,str(a.repo/'notebook'));os.environ.setdefault('LIDRA_SKIP_INIT','1')
    from inference import Inference
    cfg=a.repo/'checkpoints/hf/pipeline_lowvram_ds2.yaml';pipeline=Inference(str(cfg),compile=False)
    a.out.mkdir(parents=True,exist_ok=True);records=[]
    manifest=json.loads((a.batch/'manifest.json').read_text())
    for case in manifest:
        image=np.array(Image.open(a.batch/case['image']).convert('RGB'))
        for obj in case['objects']:
            target=a.out/case['name']/obj['id'];target.mkdir(parents=True,exist_ok=True);started=time.time()
            try:
                mask=np.array(Image.open(a.batch/obj['mask']))>0
                torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats();result=pipeline(image,mask,seed=47)
                if result.get('glb') is None:raise RuntimeError('SAM3D returned no mesh')
                result['glb'].export(target/'asset.glb')
                transforms={k:result[k].detach().cpu().tolist() for k in ['rotation','translation','scale'] if k in result}
                intrinsics=None
                if result.get('pointmap') is not None:
                    points=result['pointmap'].detach().cpu().numpy();height,width=points.shape[:2];yy,xx=np.indices((height,width));valid=np.isfinite(points).all(-1)&(points[:,:,2]>1e-5)
                    if valid.sum()>50:
                        px=-points[:,:,0][valid]/points[:,:,2][valid];py=-points[:,:,1][valid]/points[:,:,2][valid]
                        fx,cx=np.linalg.lstsq(np.stack([px,np.ones_like(px)],1),(xx[valid]+.5)/width,rcond=None)[0];fy,cy=np.linalg.lstsq(np.stack([py,np.ones_like(py)],1),(yy[valid]+.5)/height,rcond=None)[0]
                        intrinsics=[[float(fx),0,float(cx)],[0,float(fy),float(cy)],[0,0,1]]

                record=dict(case=case['name'],object=obj['id'],status='MESH_BUILT',seconds=time.time()-started,peak_gb=torch.cuda.max_memory_allocated()/2**30,transforms=transforms,intrinsics_normalized=intrinsics)
                (target/'metadata.json').write_text(json.dumps(record,indent=2));del result
            except Exception as error:
                record=dict(case=case['name'],object=obj['id'],status='FAILED',error=str(error),seconds=time.time()-started);(target/'FAILED.json').write_text(json.dumps(record,indent=2))
            records.append(record);(a.out/'results.json').write_text(json.dumps(records,indent=2));print(json.dumps(record),flush=True)


if __name__=='__main__':main()
