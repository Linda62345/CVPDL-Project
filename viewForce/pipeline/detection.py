"""Re-detect balls with SAM 3 on each final +12 deg frame and compare to the expected spheres.

Expected spheres come from expected_balls.json written by scene.py (projected center and radius in
the cropped frame, median source-photo Lab color, fraction of the sphere drawn in front in the crop).
A ball is required when front_fraction_in_crop >= check_min_front_fraction, optional when it is
between check_optional_front_fraction and that value (a detection there is neither required nor
counted as extra). Any missing required ball, extra detection, position error over tolerance or
color difference over tolerance fails the scene. Nothing is repaired here.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment
import torch
from transformers import Sam3Model, Sam3Processor

from scene import circle


def detect(image, model, processor, cfg):
    tokens = processor(images=image, text=cfg['check_prompt'], return_tensors='pt').to(model.device)
    with torch.inference_mode():
        pred = model(**tokens)
    found = processor.post_process_instance_segmentation(pred, threshold=cfg['check_confidence'],
        mask_threshold=cfg['mask_threshold'], target_sizes=tokens.original_sizes.tolist())[0]
    keep = []
    for mask, score in sorted(zip(found['masks'].cpu().numpy().astype(bool), found['scores'].float().cpu().numpy()),
                              key=lambda x: -x[1]):
        if not mask.any():
            continue
        if any((mask & m).sum() / (mask | m).sum() > cfg['nms_iou'] for m, _ in keep):
            continue
        keep.append((mask, float(score)))
    return keep


def describe(mask, lab, cfg):
    fit = circle(mask, cfg)
    if fit is not None:
        x, y, r = fit[0]
    else:
        ys, xs = np.nonzero(mask)
        x, y, r = xs.mean(), ys.mean(), np.sqrt(mask.sum() / np.pi)
    e = cfg['check_mask_erode_px']
    core = cv2.erode(mask.astype(np.uint8), np.ones((2 * e + 1,) * 2, np.uint8)) > 0
    if core.sum() < 5:
        core = mask
    return dict(u=float(x), v=float(y), radius=float(r), lab=np.median(lab[core], axis=0).tolist(),
                circle_fit=fit is not None)


def main():
    p = argparse.ArgumentParser()
    for key in ('output', 'config', 'sam'):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    cfg = json.loads(a.config.read_text())
    model = Sam3Model.from_pretrained(str(a.sam), dtype=torch.float32).cuda().eval()
    processor = Sam3Processor.from_pretrained(str(a.sam))
    rows = []
    for case in sorted(a.output.glob('scene_*')):
        exp_file = case / 'expected_balls.json'
        if not exp_file.exists():
            rows.append([case.name, '', '', '', '', '', '', 'fail', 'run.py produced no expected_balls.json'])
            continue
        exp = json.loads(exp_file.read_text())
        image = Image.open(case / 'plus12.png').convert('RGB')
        rgb = np.asarray(image)
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(float)
        found = detect(image, model, processor, cfg)
        dets = [dict(describe(m, lab, cfg), score=s) for m, s in found]
        # Detections whose center is off the table felt are not balls (rule applied to every scene).
        felt = np.asarray(Image.open(case / 'felt_mask.png')) > 0
        def on_felt(d):
            x, y = int(round(d['u'])), int(round(d['v']))
            return 0 <= x < felt.shape[1] and 0 <= y < felt.shape[0] and felt[y, x]
        off_felt = [d for d in dets if not on_felt(d)]
        dets = [d for d in dets if on_felt(d)]
        for i, (m, _) in enumerate(found):
            cv2.imwrite(str(case / f'check_mask_{i + 1:02d}.png'), m.astype(np.uint8) * 255)
        required = [b for b in exp['balls'] if b['front_fraction_in_crop'] >= cfg['check_min_front_fraction']]
        # expected 'lab' is now the eroded-core median of the source mask, same measure as describe()
        optional = [b for b in exp['balls'] if cfg['check_optional_front_fraction'] <= b['front_fraction_in_crop'] < cfg['check_min_front_fraction']]
        pool = required + optional
        reasons = []
        pairs = []
        if pool and dets:
            cost = np.array([[np.hypot(d['u'] - b['u'], d['v'] - b['v']) / b['radius'] for d in dets] for b in pool])
            ri, ci = linear_sum_assignment(cost)
            pairs = [(pool[i], dets[j]) for i, j in zip(ri, ci) if cost[i, j] < 2.0]
        matched_exp = {b['id'] for b, _ in pairs}
        matched_det = {id(d) for _, d in pairs}
        max_pos, max_col = 0.0, 0.0
        for b, d in pairs:
            err = float(np.hypot(d['u'] - b['u'], d['v'] - b['v']))
            col = float(np.linalg.norm(np.array(d['lab']) - np.array(b['lab'])))
            is_req = b['id'] in {x['id'] for x in required}
            if is_req:
                max_pos, max_col = max(max_pos, err), max(max_col, col)
            tol = max(cfg['check_position_tol_min_px'], cfg['check_position_tol_radius'] * b['radius'])
            if is_req and err > tol:
                reasons.append(f"ball {b['id']} position error {err:.1f}px > {tol:.1f}px")
            if is_req and col > cfg['check_color_tol_lab']:
                reasons.append(f"ball {b['id']} color diff {col:.1f} > {cfg['check_color_tol_lab']}")
        for b in required:
            if b['id'] not in matched_exp:
                reasons.append(f"ball {b['id']} expected at ({b['u']:.0f},{b['v']:.0f}) not detected")
        for d in dets:
            if id(d) not in matched_det:
                reasons.append(f"extra detection at ({d['u']:.0f},{d['v']:.0f}) r={d['radius']:.1f}")
        record = dict(ignored_off_felt=off_felt, expected_required=[b['id'] for b in required], optional=[b['id'] for b in optional],
                      detections=dets, matches=[dict(expected=b['id'], u=d['u'], v=d['v']) for b, d in pairs],
                      reasons=reasons)
        (case / 'ball_check.json').write_text(json.dumps(record, indent=2))
        rows.append([case.name, len(required), len(dets), len(off_felt), round(max_pos, 2), round(max_col, 2),
                     len(optional), 'pass' if not reasons else 'fail', '; '.join(reasons)])
        print(rows[-1], flush=True)
    with (a.output / 'ball_check.csv').open('w') as f:
        w = csv.writer(f)
        w.writerow(['scene', 'expected_balls', 'detected_balls_on_felt', 'ignored_off_felt', 'max_position_error_px',
                    'max_color_diff_lab', 'optional_partial_balls', 'result', 'reason'])
        w.writerows(rows)


if __name__ == '__main__':
    main()
