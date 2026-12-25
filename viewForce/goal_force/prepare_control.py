"""Physics-guided Goal Force inputs from one ViewForce run/view (no scene branching).
args: run_dir frames_dir view work_dir force_magnitude caption
Per scene: images/<scene>.png = our rendered frame 0 of that view, letterboxed into 832x480 if portrait;
<scene>.csv in Goal Force format (projectile = struck ball, angle = its initial direction in the frame, 0 deg right,
90 deg up); control/<scene>.npy = (81, 480, 832, 2) float16: channel 0 a Gaussian blob (radius 20, as Goal Force
draws its force blob) on the struck ball's simulated position at every Goal Force frame (our 49 frames resampled
linearly in time onto 81), channel 1 the same for every other ball our physics moves (balls it hits).
Also cases_pending.json for verifier/verify.py (Goal Force+physics videos and our own view videos, same framing)."""
import csv, json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image

run, frames, view, work = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
force, caption = float(sys.argv[5]), sys.argv[6]
GW, GH, NF = 832, 480, 81
(work / 'images').mkdir(parents=True, exist_ok=True); (work / 'control').mkdir(exist_ok=True)
yy, xx = np.mgrid[:GH, :GW].astype(np.float32)
blob = lambda x, y: np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 20.0 ** 2))
csvs, cases = [], []
for sc in sorted(p for p in run.glob('scene_*') if (p / view / 'plan.json').exists()):
    plan = json.loads((sc / view / 'plan.json').read_text()); tid = json.loads((sc / 'physics.json').read_text())['target']
    im = Image.open(frames / sc.name / view / '000.png').convert('RGB'); W, H = im.size
    s = min(GW / W, GH / H); ox, oy = (GW - W * s) / 2, (GH - H * s) / 2
    canvas = Image.new('RGB', (GW, GH)); canvas.paste(im.resize((round(W * s), round(H * s)), Image.LANCZOS), (round(ox), round(oy)))
    canvas.save(work / 'images' / f'{sc.name}.png')
    F = len(plan); ids = [b['id'] for b in plan[0] if b['moving']]
    pos = {i: np.array([[ox + s * b['u'], oy + s * b['v']] for fr in plan for b in fr if b['id'] == i]) for i in ids}
    t = np.linspace(0, F - 1, NF)
    ctl = np.zeros((NF, GH, GW, 2), np.float32)
    for i in ids:
        u = np.interp(t, np.arange(F), pos[i][:, 0]); v = np.interp(t, np.arange(F), pos[i][:, 1])
        for f in range(NF): ctl[f, ..., 0 if i == tid else 1] += blob(u[f], v[f])
    np.save(work / 'control' / f'{sc.name}.npy', np.clip(ctl, 0, 1).astype(np.float16))
    p0 = pos[tid][0]; step = next((pos[tid][k] - p0 for k in range(1, F) if np.linalg.norm(pos[tid][k] - p0) > 2), np.array([1., 0]))
    ang = math.degrees(math.atan2(-step[1], step[0])) % 360
    row = dict(image=f'{sc.name}.png', projectile_force_angle=round(ang, 1), projectile_force_magnitude=force, projectile_coordx=round(p0[0], 1),
               projectile_coordy=round(GH - p0[1], 1), projectile_mass=-1, target_indirect_force_angle=-1, target_indirect_force_magnitude=-1,
               target_coordx=round(p0[0], 1), target_coordy=round(GH - p0[1], 1), target_mass=-1, width=GW, height=GH, caption=caption)
    with open(work / f'{sc.name}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(row)); w.writeheader(); w.writerow(row)
    csvs.append(str(work / f'{sc.name}.csv'))
    rad = [b['radius'] for b in plan[0] if b['id'] == tid][0]
    cases.append(dict(method='GoalForce+physics', scene=sc.name, view=view[5:], video=f'GFVIDEO:{sc.name}', target=p0.tolist(), radius=rad * s))
    cases.append(dict(method='ViewForce-long', scene=sc.name, view=view[5:], video=str(sc / view / 'video.mp4'),
                      target=[plan[0][[b['id'] for b in plan[0]].index(tid)]['u'], plan[0][[b['id'] for b in plan[0]].index(tid)]['v']], radius=rad))
    print(sc.name, 'moving', ids, 'angle', round(ang, 1), 'frame', (W, H), '->', (GW, GH), flush=True)
(work / 'csv_list.txt').write_text(' '.join(csvs)); (work / 'cases_pending.json').write_text(json.dumps(cases, indent=1))
