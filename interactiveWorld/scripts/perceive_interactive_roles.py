"""Fixed text concepts and depth model for all photos, no supplied geometry."""
import argparse,json,time,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compiler.perception_roles import LABELS
if __name__=='__main__':
 import torch
 from transformers import Sam3Model,Sam3Processor,AutoImageProcessor,AutoModelForDepthEstimation
 p=argparse.ArgumentParser();p.add_argument('--sam3',required=True);p.add_argument('--depth',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);torch.set_num_threads(4)
 model=Sam3Model.from_pretrained(a.sam3,local_files_only=True,attn_implementation='eager').cuda().eval();proc=Sam3Processor.from_pretrained(a.sam3,local_files_only=True);dp=AutoImageProcessor.from_pretrained(a.depth,local_files_only=True);dm=AutoModelForDepthEstimation.from_pretrained(a.depth,local_files_only=True).cuda().eval()
 (a.out/'freeze.json').write_text(json.dumps(dict(labels=LABELS,threshold=.35,manual_annotations=False,concept_bank_sha256=hashlib.sha256(json.dumps(LABELS,sort_keys=True).encode()).hexdigest(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),indent=2));records=[]
 for entry in json.loads(a.manifest.read_text()):
  start=time.time();out=a.out/entry['name'];(out/'assets').mkdir(parents=True);im=Image.open(a.manifest.parent/entry['image']).convert('RGB');im.save(out/'assets/original.jpg',quality=95);W,H=im.size;obs=[];masks=[]
  try:
   with torch.inference_mode():
    vision=model.get_vision_features(pixel_values=proc(images=im,return_tensors='pt').to('cuda').pixel_values)
    for label,role in LABELS.items():
     result=proc.post_process_instance_segmentation(model(vision_embeds=vision,**proc(text=label,return_tensors='pt').to('cuda')),threshold=.35,mask_threshold=.5,target_sizes=[[H,W]])[0]
     for mask,box,score in zip(result['masks'],result['boxes'],result['scores']):
      mask=mask.cpu().numpy().astype(bool).squeeze()
      if mask.sum()<30:continue
      masks.append(mask);obs.append(dict(label=label,role=role,score=float(score),box=box.cpu().tolist(),single_instance_proposal=True))
    inputs=dp(images=im,return_tensors='pt').to('cuda');pred=dm(**inputs);depth=dp.post_process_depth_estimation(pred,target_sizes=[(H,W)])[0]['predicted_depth'].cpu().numpy()
   np.savez_compressed(out/'perception.npz',masks=np.array(masks),depth=depth);(out/'observations.json').write_text(json.dumps(obs,indent=2));record=dict(name=entry['name'],input_sha256=hashlib.sha256((a.manifest.parent/entry['image']).read_bytes()).hexdigest(),status='PERCEIVED',proposals=len(obs),counts={label:sum(o['label']==label for o in obs) for label in LABELS},seconds=time.time()-start)
  except Exception as e:record=dict(name=entry['name'],status='FAILED',error=str(e))
  records.append(record);(a.out/'results.json').write_text(json.dumps(records,indent=2));print(json.dumps(record),flush=True)
