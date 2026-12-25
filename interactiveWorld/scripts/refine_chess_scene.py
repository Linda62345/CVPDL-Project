"""Apply exact-mask semantic priors and automatically reconstructed car assets."""
import argparse,json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compiler.chess_priors import complete_piece
from compiler.scene_constraints import project_layout
p=argparse.ArgumentParser();p.add_argument('--world',type=Path,required=True);p.add_argument('--types',type=Path);p.add_argument('--disable-vlm-prior',action='store_true');p.add_argument('--cars',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
if a.out.exists():raise ValueError('Fresh output required')
if not a.disable_vlm_prior and not a.types:raise ValueError('--types is required unless --disable-vlm-prior')
shutil.copytree(a.world.parent,a.out,ignore=shutil.ignore_patterns('world.json'));w=json.loads(a.world.read_text());types={r['id']:r for r in json.loads(a.types.read_text())} if a.types and not a.disable_vlm_prior else {};cw=json.loads(a.cars.read_text());cars={o['id']:o for o in cw['objects']}
import hashlib
for i,o in enumerate(w['objects']):
 if o['shape']=='lathe' and not a.disable_vlm_prior:w['objects'][i]=complete_piece(o,types[o['id']],a.out)
 elif o.get('label')=='toy car':
  c=cars[o['id']]
  if hashlib.sha256((a.world.parent/o['source_mask']).read_bytes()).digest()!=hashlib.sha256((a.cars.parent/c['source_mask']).read_bytes()).digest():raise ValueError('Car mask hash mismatch')
  shutil.copy2(a.cars.parent/c['mesh_asset'],a.out/c['mesh_asset']);c['collision_proxy']='fitted_box';c['collision_proxy_reason']='Stable coarse chassis; wheels are visual, not articulated';w['objects'][i]=c
w=project_layout(w,iterations=300,clearance=.0003);w['completion_method']={'piece_types':'disabled: observed silhouettes' if a.disable_vlm_prior else 'Qwen3-VL-30B-A3B exact-mask crop classification','piece_shapes':'observed silhouette revolution' if a.disable_vlm_prior else 'shared category priors','cars':'SAM3D automatic masks and inferred alignment','manual_positions':False,'manual_masks':False,'guaranteed_complete':False}
(a.out/'world.json').write_text(json.dumps(w,indent=2));print(json.dumps({'objects':len(w['objects']),'piece_types':[o.get('piece_type','unknown') for o in w['objects'] if o['shape']=='lathe'],'layout':w['layout_constraints']},indent=2))
