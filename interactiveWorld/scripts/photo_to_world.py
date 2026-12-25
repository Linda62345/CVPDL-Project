"""One photo, one fixed perception bank, optional learned shape completion.

Neural stages need a GPU. No coordinates, masks, instance
counts, per-image settings or manual reference accepted by this entry point.
"""
import argparse,json,subprocess,sys,hashlib,shutil,urllib.request,os,time
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compiler.multibody_scene import compile_multibody

def main():
 p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--sam3',required=True);p.add_argument('--depth',required=True);p.add_argument('--sam3d-repo',type=Path,required=True);p.add_argument('--sam3d-python',type=Path,required=True);p.add_argument('--mesh-deps',type=Path,required=True);p.add_argument('--physics-vendor',type=Path,help='Optional Cannon-es module for automatic action selection and labeled physics preview');p.add_argument('--vlm-endpoint',default='http://127.0.0.1:11440');a=p.parse_args()
 a.out=a.out.resolve();a.image=a.image.resolve()
 started=time.monotonic();a.out.mkdir(parents=True,exist_ok=False);scripts=Path(__file__).resolve().parent;record=dict(entry_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),input_sha256=hashlib.sha256(a.image.read_bytes()).hexdigest(),manual_positions=False,manual_masks=False,status='STARTED')
 def run(script,args,python=sys.executable):
  env=os.environ.copy()
  if str(python)!=sys.executable:
   prefix=str(Path(python).resolve().parent.parent);env.update(CONDA_PREFIX=prefix,PATH=prefix+'/bin:'+env.get('PATH',''))
  subprocess.run([str(python),str(scripts/script),*map(str,args)],check=True,env=env)
 try:
  request=urllib.request.Request(a.vlm_endpoint+'/api/generate',data=json.dumps({'model':'qwen3-vl:30b-a3b-instruct-q4_K_M','keep_alive':0}).encode(),headers={'Content-Type':'application/json'});urllib.request.urlopen(request,timeout=60).read()
  manifest=a.out/'inputs.json';manifest.write_text(json.dumps([dict(name='scene',image=str(a.image))]))
  run('perceive_interactive_roles.py',['--sam3',a.sam3,'--depth',a.depth,'--manifest',manifest,'--out',a.out/'perception'])
  perceived=json.loads((a.out/'perception/results.json').read_text());
  if perceived[0]['status']!='PERCEIVED':raise RuntimeError(perceived[0]['error'])
  source=a.out/'perception/scene';rgb=np.array(Image.open(source/'assets/original.jpg').convert('RGB'));data=np.load(source/'perception.npz');obs=[dict(o,mask=m) for o,m in zip(json.loads((source/'observations.json').read_text()),data['masks'])]
  w=compile_multibody(rgb,data['depth'],obs,a.out/'base');world=a.out/'base/world.json'
  if any(o['shape']=='lathe' for o in w['objects']):
   run('type_chess_pieces.py',['--world',world,'--out',a.out/'types','--endpoint',a.vlm_endpoint])
   request=urllib.request.Request(a.vlm_endpoint+'/api/generate',data=json.dumps({'model':'qwen3-vl:30b-a3b-instruct-q4_K_M','keep_alive':0}).encode(),headers={'Content-Type':'application/json'})
   urllib.request.urlopen(request,timeout=60).read()
   cars=[o for o in w['objects'] if o.get('label')=='toy car']
   if cars:
    batch=a.out/'asset_batch';batch.mkdir();shutil.copy2(source/'assets/original.jpg',batch/'original.jpg');jobs=[]
    for o in cars:
     name=o['id']+'_mask.png';shutil.copy2(a.out/'base'/o['source_mask'],batch/name);jobs.append(dict(id=o['id'],mask=name))
    (batch/'manifest.json').write_text(json.dumps([dict(name='scene',image='original.jpg',objects=jobs)]))
    run('infer_automatic_object_assets.py',['--repo',a.sam3d_repo,'--batch',batch,'--out',a.out/'car_assets'],a.sam3d_python)
    asset_results=json.loads((a.out/'car_assets/results.json').read_text())
    if len(asset_results)!=len(cars) or any(r['status']!='MESH_BUILT' for r in asset_results):raise RuntimeError('Automatic car reconstruction incomplete; inspect preserved asset failures')
    subset=dict(w,objects=cars);(a.out/'base/cars.json').write_text(json.dumps(subset))
    run('assemble_automatic_mesh.py',['--repo',a.sam3d_repo,'--world',a.out/'base/cars.json','--assets',a.out/'car_assets/scene','--deps',a.mesh_deps,'--out',a.out/'car_mesh'],a.sam3d_python)
    for o in cars:
     dest=a.out/'car_mesh'/o['source_mask'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(a.out/'base'/o['source_mask'],dest)
    car_world=a.out/'car_mesh/world.json'
   else:
    (a.out/'base/cars.json').write_text(json.dumps(dict(w,objects=[])));car_world=a.out/'base/cars.json'
   run('refine_chess_scene.py',['--world',world,'--types',a.out/'types/results.json','--cars',car_world,'--out',a.out/'scene']);world=a.out/'scene/world.json'
  elif any(o.get('role')=='floating' for o in w['objects']):
   batch=a.out/'asset_batch';batch.mkdir();shutil.copy2(source/'assets/original.jpg',batch/'original.jpg');jobs=[]
   for o in w['objects']:
    name=o['id']+'_mask.png';shutil.copy2(a.out/'base'/o['source_mask'],batch/name);jobs.append(dict(id=o['id'],mask=name))
   (batch/'manifest.json').write_text(json.dumps([dict(name='scene',image='original.jpg',objects=jobs)]))
   run('infer_automatic_object_assets.py',['--repo',a.sam3d_repo,'--batch',batch,'--out',a.out/'shape_assets'],a.sam3d_python)
   results=json.loads((a.out/'shape_assets/results.json').read_text())
   if len(results)!=len(jobs) or any(r['status']!='MESH_BUILT' for r in results):raise RuntimeError('Floating-object reconstruction incomplete; preserve failures')
   w['config']={'collision_mode':'single_convex'};(a.out/'base/world.json').write_text(json.dumps(w))
   run('assemble_automatic_mesh.py',['--repo',a.sam3d_repo,'--world',a.out/'base/world.json','--assets',a.out/'shape_assets/scene','--deps',a.mesh_deps,'--out',a.out/'shape_mesh'],a.sam3d_python)
   shutil.copytree(a.out/'base/assets',a.out/'shape_mesh/assets',dirs_exist_ok=True)
   run('finalize_floating_assets.py',['--world',a.out/'shape_mesh/world.json','--out',a.out/'scene']);world=a.out/'scene/world.json'
  else:
   shutil.copytree(a.out/'base',a.out/'scene');world=a.out/'scene/world.json'
  if a.physics_vendor:
   vendor=a.physics_vendor.resolve();compiled=json.loads(world.read_text())
   if not compiled.get('joints') and sum(o.get('mass',0)>0 for o in compiled['objects'])>=2:
    subprocess.run(['node',str(scripts/'select_gentle_action.mjs'),str(world),str(vendor),str(a.out/'action_selected')],check=True);world=a.out/'action_selected/world.json'
   subprocess.run(['node',str(scripts/'export_interaction_preview.mjs'),str(world),str(vendor)],check=True)
  final=json.loads(world.read_text());record.update(status='BUILT_REQUIRES_REVIEW',objects=len(final['objects']),joints=len(final.get('joints',[])),world=str(world),generalization_verified=False)
 except Exception as e:record.update(status='FAILED',error=str(e));raise
 finally:
  record['elapsed_seconds']=time.monotonic()-started
  (a.out/'result.json').write_text(json.dumps(record,indent=2))
 print(json.dumps(record))
if __name__=='__main__':main()
