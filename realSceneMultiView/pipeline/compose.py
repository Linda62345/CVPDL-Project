"""Assemble every view's frames (filled plate x shadow, then moving-ball layers), encode mp4, and run the per-frame
acceptance (SAM 3 on every frame; same rule for all scenes and views):
  ball count within [required, required + optional] of the plan (front fraction >= 0.5 and fully inside = required)
  each required moving ball: detection within max(3px, 0.5r) of its planned position
  each required static ball: detected position drift vs its frame-0 detection <= video_static_ball_tol_px
  ghost: no detection within 0.5r of a moving ball's start position once it has moved > 2r (and no ball planned there)
  pixels changed vs frame 0 outside the union of moving-ball layers and shadow maps = 0
  generated-region pixels changed outside that union = 0 (fill flicker)
Physics checks come from physics.json (view independent). Writes video.mp4 + check.json per view and video_check.csv.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image
from scipy.optimize import linear_sum_assignment
from transformers import Sam3Model, Sam3Processor

from detection import detect, describe

root, cfg_path, sam, ffmpeg, frame_root = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
only = sys.argv[6].split(',') if len(sys.argv) > 6 else None
cfg = json.loads(cfg_path.read_text())
model = Sam3Model.from_pretrained(str(sam), dtype=torch.float32).cuda().eval()
processor = Sam3Processor.from_pretrained(str(sam))

for vd in sorted(root.glob('*_*/view_*')):
    if only and vd.parent.name not in only: continue
    if not (vd / 'fill.json').exists() or (vd / 'check.json').exists(): continue
    plate = np.asarray(Image.open(vd / 'filled.png').convert('RGB')).astype(np.float32)
    fill = np.asarray(Image.open(vd / 'filled_mask.png')) > 0
    L = np.load(vd / 'layers.npz'); Sh = L['shadow']; Lr = L['rgb']; La = L['alpha']
    plan = json.loads((vd / 'plan.json').read_text())
    fdir = frame_root / vd.parent.name / vd.name; fdir.mkdir(parents=True, exist_ok=True)
    allowed = (La > 0).any(0) | (Sh < 255).any(0)
    first = None; outside = 0; flicker = 0; counts = []; reasons = []; track_err = 0.0; drift = 0.0; ref = {}
    for f in range(len(plan)):
        s = Sh[f].astype(np.float32)[..., None] / 255; a = La[f].astype(np.float32)[..., None] / 255
        img = np.uint8(np.clip(np.rint(plate * s * (1 - a) + Lr[f]), 0, 255))
        Image.fromarray(img).save(fdir / f'{f:03d}.png')
        if first is None: first = img
        else:
            ch = np.any(img != first, axis=2)
            outside += int((ch & ~allowed).sum()); flicker += int((ch & fill & ~allowed).sum())
        lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(float)
        dets = [describe(m, lab, cfg) for m, _ in detect(Image.fromarray(img), model, processor, cfg)]
        P = np.array([[d['u'], d['v']] for d in dets]).reshape(-1, 2); counts.append(len(dets))
        req = [b for b in plan[f] if b['required']]; mx = sum(b['required'] or b['optional'] for b in plan[f])
        if not len(req) <= len(dets) <= mx: reasons.append(f'frame {f}: {len(dets)} balls, expected {len(req)}-{mx}')
        if len(req) and len(P):
            E = np.array([[b['u'], b['v']] for b in req])
            cost = np.linalg.norm(E[:, None] - P[None], axis=2); ii, jj = linear_sum_assignment(cost)
            got = {req[i]['id']: (P[j], cost[i, j]) for i, j in zip(ii, jj) if cost[i, j] <= 2 * req[i]['radius']}
        else: got = {}
        for b in req:
            if b['id'] not in got: reasons.append(f"frame {f}: ball {b['id']} not found"); continue
            pnt, e = got[b['id']]
            if b['moving']:
                track_err = max(track_err, float(e))
                if e > max(3, .5 * b['radius']): reasons.append(f"frame {f}: moving ball {b['id']} off plan {e:.1f}px")
            else:
                if b['id'] in ref: drift = max(drift, float(np.linalg.norm(pnt - ref[b['id']])))
                else: ref[b['id']] = pnt
        for b0, b in zip(plan[0], plan[f]):
            if not b['moving'] or np.hypot(b['u'] - b0['u'], b['v'] - b0['v']) < 2 * b0['radius']: continue
            if any(np.hypot(o['u'] - b0['u'], o['v'] - b0['v']) < b0['radius'] for o in plan[f]): continue
            if len(P) and np.min(np.hypot(P[:, 0] - b0['u'], P[:, 1] - b0['v'])) < .5 * b0['radius']:
                reasons.append(f"frame {f}: ghost at start of ball {b['id']}")
    if drift > cfg['video_static_ball_tol_px']: reasons.append(f'static ball drift {drift:.2f}px')
    if outside: reasons.append(f'{outside} px changed outside moving layers')
    if flicker: reasons.append(f'{flicker} generated-region px flicker')
    subprocess.run([ffmpeg, '-y', '-v', 'error', '-framerate', str(cfg['video_fps']), '-i', str(fdir / '%03d.png'), '-c:v', 'libx264',
                    '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(vd / 'video.mp4')], check=True)
    uniq = list(dict.fromkeys(reasons))
    res = dict(frames=len(plan), detected_range=[min(counts), max(counts)], max_moving_track_error_px=track_err,
               max_static_drift_px=drift, outside_changed_px=outside, fill_flicker_px=flicker,
               result='pass' if not uniq else 'fail', reasons=uniq[:12], n_reasons=len(uniq))
    (vd / 'check.json').write_text(json.dumps(res, indent=2))
    print(vd.parent.name, vd.name, res['result'], uniq[:3], flush=True)

rows = []
for vd in sorted(root.glob('*_*/view_*')):
    if not (vd / 'check.json').exists(): continue
    c = json.loads((vd / 'check.json').read_text()); fj = json.loads((vd / 'fill.json').read_text())
    v = json.loads((vd / 'view.json').read_text()); ph = json.loads((vd.parent / 'physics.json').read_text())['checks']
    rows.append([vd.parent.name, v['angle'], round(100 * v['canvas_hole_fraction'], 2), round(100 * v['hole_fraction'], 2), fj['seed'],
                 fj['result'], '; '.join(fj['reasons'])[:200], c['detected_range'], round(c['max_moving_track_error_px'], 2),
                 round(c['max_static_drift_px'], 2), c['outside_changed_px'], c['fill_flicker_px'], c['result'], '; '.join(c['reasons'])[:300],
                 ph['result'], ph['wall_hits'], ph['photo_border_hits'], ph['ball_collisions'], round(max([b['error_deg'] for b in ph['bounces']] or [0]), 3),
                 f"{ph['max_momentum_rel_error']:.1e}", round(ph['min_slack_r'], 4), '; '.join(v['flags'])])
with open(root / 'video_check.csv', 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['scene', 'angle', 'canvas_black_percent', 'generated_percent', 'fill_seed', 'fill_check', 'fill_reasons', 'detected_range',
                'max_moving_track_error_px', 'max_static_drift_px', 'outside_changed_px', 'fill_flicker_px', 'video_check', 'video_reasons',
                'physics_check', 'wall_hits', 'photo_border_wall_hits', 'ball_collisions', 'max_bounce_angle_error_deg',
                'max_momentum_rel_error', 'min_boundary_slack_r', 'framing_flags'])
    w.writerows(rows)
