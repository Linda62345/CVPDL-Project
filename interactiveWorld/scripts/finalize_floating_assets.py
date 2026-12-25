"""Apply shared buoyant hull policy after mask-conditioned mesh reconstruction."""
import argparse,json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compiler.floating_scene import refresh_floating_envelopes
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--world',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 if a.out.exists():raise ValueError('Fresh output required')
 shutil.copytree(a.world.parent,a.out);w=refresh_floating_envelopes(json.loads(a.world.read_text()));(a.out/'world.json').write_text(json.dumps(w,indent=2));print('Updated floating envelopes:',sum(o.get('role')=='floating' for o in w['objects']))
