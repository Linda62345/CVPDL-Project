"""Write <run>/cases.json for verify.py from a pipeline run (every <scene>/view_*/video.mp4). args: run_dir"""
import json, sys
from pathlib import Path

run = Path(sys.argv[1]); cases = []
for vd in sorted(run.glob('*_*/view_*')):
    if not (vd / 'video.mp4').exists(): continue
    first = json.loads((vd / 'plan.json').read_text())[0]
    tid = json.loads((vd.parent / 'physics.json').read_text())['target']
    target = next(b for b in first if b['id'] == tid)
    cases.append(dict(method='ViewForce', scene=vd.parent.name, view=vd.name[5:], seed=0, video=str((vd / 'video.mp4').relative_to(run)),
                      target=[target['u'], target['v']], radius=target['radius'],
                      moving_uv=[[b['u'], b['v']] for b in first if b['moving'] and b['id'] != tid],
                      pockets_uv=json.loads((vd / 'view.json').read_text()).get('pockets_uv', [])))
(run / 'cases.json').write_text(json.dumps(cases, indent=1)); print(len(cases), 'clips')
