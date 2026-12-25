"""Physics report for one run: per scene a speed-vs-frame plot (every moving ball, r/frame) next to the top-down
trajectory, and physics_summary.csv: boundary slack, wall / photo-border hits, shot scale, bounce angle error,
deceleration (constant, r/frame^2), collision momentum error and kinetic-energy ratio, end speed, result.
Shadows: the moving shadow map is warped with the ball's plane position every frame (same homography as the
ball's ground contact), so it follows the ball by construction; balls near a cushion use the same rule."""
import csv, json, sys
from pathlib import Path
import numpy as np
import cv2
COL = [(200, 60, 20), (20, 140, 20), (20, 20, 200), (150, 0, 150), (0, 140, 200), (90, 90, 90)]


def speed_plot(sp, moving, events, title):
    W, H, L, B = 640, 360, 60, 40
    img = np.full((H, W, 3), 255, np.uint8); F = sp.shape[0]; top = max(sp[:, [j - 1 for j in moving]].max() * 1.1, 1e-6)
    X = lambda f: int(L + (W - L - 15) * f / max(F, 1)); Y = lambda v: int(H - B - (H - B - 30) * v / top)
    cv2.line(img, (L, H - B), (W - 15, H - B), (0, 0, 0), 1); cv2.line(img, (L, 30), (L, H - B), (0, 0, 0), 1)
    for e in events:
        cv2.line(img, (X(e['t']), 30), (X(e['t']), H - B), (0, 0, 255) if e['type'] == 'wall' else (0, 160, 0), 1)
    for k, j in enumerate(moving):
        pts = np.array([(X(f + .5), Y(v)) for f, v in enumerate(sp[:, j - 1])], np.int32)
        cv2.polylines(img, [pts], False, COL[k % len(COL)], 2, cv2.LINE_AA)
        cv2.putText(img, f'ball {j}', (W - 110, 50 + 18 * k), 0, .5, COL[k % len(COL)], 1, cv2.LINE_AA)
    for v in np.linspace(0, top, 5): cv2.putText(img, f'{v:.2f}', (5, Y(v) + 4), 0, .4, (0, 0, 0), 1)
    for f in range(0, F + 1, 10): cv2.putText(img, str(f), (X(f) - 6, H - B + 16), 0, .4, (0, 0, 0), 1)
    cv2.putText(img, title, (L, 20), 0, .5, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.putText(img, 'frame', (W // 2, H - 5), 0, .45, (0, 0, 0), 1); cv2.putText(img, 'r/frame', (5, 18), 0, .4, (0, 0, 0), 1)
    return img

root = Path(sys.argv[1]); rows = []
for sc in sorted(root.glob('*_*')):
    pj = sc / 'physics.json'
    if not pj.exists(): continue
    ph = json.loads(pj.read_text()); pos = np.array(ph['positions_over_r']); ck = ph['checks']
    sp = np.linalg.norm(np.diff(pos, axis=0), axis=2)
    pl = speed_plot(sp, ph['moving'], ph['events'], f'{sc.name} speed (red line = cushion, green = ball hit)')
    td = cv2.imread(str(sc / 'physics_topdown.png'))
    if td is not None:
        td = cv2.resize(td, (int(td.shape[1] * 360 / td.shape[0]), 360)); pl = np.hstack([pl, td])
    cv2.imwrite(str(sc / 'physics_speed.png'), pl)
    ke = []
    for e in ph['events']:
        if e['type'] != 'ball': continue
        b = sum(np.dot(e[k], e[k]) for k in ('vi_in', 'vj_in')); a = sum(np.dot(e[k], e[k]) for k in ('vi_out', 'vj_out'))
        ke.append(a / max(b, 1e-12))
    rows.append(dict(scene=sc.name, moving=' '.join(map(str, ph['moving'])), shot_scale=round(ph.get('shot_scale', 1), 3),
                     min_boundary_slack_r=round(ck['min_slack_r'], 3), cushion_hits=ck['wall_hits'], photo_border_hits=ck['photo_border_hits'],
                     max_bounce_error_deg=round(max([b['error_deg'] for b in ck['bounces']], default=0), 3),
                     deceleration_r_per_frame2=round(ck['friction_step_r'], 5), max_speed_jump_r=round(ck['max_speed_jump_r'], 5),
                     ball_collisions=ck['ball_collisions'], max_momentum_rel_error=ck['max_momentum_rel_error'],
                     energy_ratio_after_before=' '.join(f'{x:.3f}' for x in ke), end_speed_r=ck['end_speed_r'], result=ck['result'],
                     reasons='; '.join(ck['reasons'])))
with open(root / 'physics_summary.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows: print(r)
