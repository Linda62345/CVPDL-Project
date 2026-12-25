"""Per-frame physics verifier. The same code and thresholds score Goal Force clips and our renderings.
args: cases.json out.csv config sam
cases: [{method, scene, view, video, target:[u,v], radius, moving_uv?, pockets_uv?, seed?}], video relative to cases.json.

Per frame: SAM 3 ball centres. Balls are linked frame to frame into tracks (Hungarian, gate 3 r, a track may skip up to 3
frames). Edge band = 2 r from the picture border. A ball may leave the picture; it may not appear, vanish or split inside it.
 1 pass_count: no track of >= 3 frames starts after frame 0 or ends before the last frame away from the edge band. A track that
   ends within 2.5 r of a pocket mouth (pockets_uv, in video pixels) has dropped in and is not counted.
 2 pass_track: the struck ball is never lost for > 2 frames while it is inside the picture.
 3 pass_cushion_deep: the struck ball's centre is never more than 1 r outside the felt for >= 2 consecutive frames. Judged only
   where the ball comes within 1.5 r of the cushion line (reached_cushion), otherwise empty. This is the cushion criterion of
   the report; pass_cushion is the same test without the 1 r margin and is kept as a diagnostic column.
 4 pass_still: balls that were not hit drift <= 0.1 r (balls the physics moves, moving_uv, are exempt).
 5 pass_speed: once the struck ball has moved 2 r, its speed never rises by > 0.5 r/frame.
A clip passes when 1, 2, 4, 5 pass and 3 passes or was not reached.
"""
import csv, json, sys
from pathlib import Path
import cv2, imageio.v2 as imageio, numpy as np, torch
from PIL import Image
from scipy.ndimage import binary_fill_holes, distance_transform_edt
from scipy.optimize import linear_sum_assignment
from transformers import Sam3Model, Sam3Processor
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
from detection import detect, describe

cases, out, cfg, sam = [dict(c, video=str(Path(sys.argv[1]).resolve().parent / c['video'])) for c in json.loads(Path(sys.argv[1]).read_text())], Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text()), sys.argv[4]
model = Sam3Model.from_pretrained(sam, dtype=torch.float32).cuda().eval(); processor = Sam3Processor.from_pretrained(sam)
EDGE, GATE, SKIP, MINLEN = 2.0, 3.0, 3, 3


def balls(img):
    lab = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2LAB).astype(float)
    return np.array([[d['u'], d['v']] for d in (describe(m, lab, cfg) for m, _ in detect(img, model, processor, cfg))]).reshape(-1, 2)


def felt(img):
    tok = processor(images=img, text=cfg['prompts']['felt'], return_tensors='pt').to(model.device)
    with torch.inference_mode(): pred = model(**tok)
    f = processor.post_process_instance_segmentation(pred, threshold=cfg['check_confidence'], mask_threshold=cfg['mask_threshold'],
                                                     target_sizes=tok.original_sizes.tolist())[0]['masks'].cpu().numpy().astype(bool)
    return binary_fill_holes(f.any(0)) if len(f) else np.ones(np.asarray(img).shape[:2], bool)


def tracks(dets, r):
    T = []   # each: dict(pts={t: xy})
    for t, P in enumerate(dets):
        live = [k for k, tr in enumerate(T) if 0 < t - max(tr) <= SKIP + 1]
        used = set()
        if live and len(P):
            cost = np.array([[np.linalg.norm(P[j] - T[k][max(T[k])]) / (t - max(T[k])) for j in range(len(P))] for k in live])
            for i, j in zip(*linear_sum_assignment(cost)):
                if cost[i, j] < GATE * r: T[live[i]][t] = P[j]; used.add(j)
        for j in range(len(P)):
            if j not in used: T.append({t: P[j]})
    return T


POCKET = 2.5
rows = []
for c in cases:
    frames = [Image.fromarray(f) for f in imageio.get_reader(c['video'])]
    r = c['radius']; table = felt(frames[0]); H, W = table.shape; n = len(frames)
    pk = np.array(c.get('pockets_uv') or [], float).reshape(-1, 2)
    near_edge = lambda p: min(p[0], p[1], W - 1 - p[0], H - 1 - p[1]) < EDGE * r or (len(pk) > 0 and np.linalg.norm(pk - p, axis=1).min() < POCKET * r)
    dets = [balls(f) for f in frames]
    T = tracks(dets, r)
    ev = 0
    for tr in T:
        if len(tr) < MINLEN: continue
        a, b = min(tr), max(tr)
        if a > 0 and not near_edge(tr[a]): ev += 1
        if b < n - 1 and not near_edge(tr[b]): ev += 1
    # struck ball = the frame-0 track nearest the given target
    t0 = [tr for tr in T if 0 in tr]
    tgt = min(t0, key=lambda tr: np.linalg.norm(tr[0] - np.array(c['target']))) if t0 else {}
    if tgt and np.linalg.norm(tgt[0] - np.array(c['target'])) > GATE * r: tgt = {}
    lost = 0
    if tgt:
        ks = sorted(tgt)
        for a, b in zip(ks, ks[1:]):
            if b - a - 1 > 2 and not near_edge(tgt[a]): lost += b - a - 1
        if ks[-1] < n - 1 and not near_edge(tgt[ks[-1]]): lost += n - 1 - ks[-1]
    else: lost = n
    # cushion line: felt outline that is not the picture border
    pad = np.pad(table, 1, mode='edge')
    dist_out = distance_transform_edt(pad)[1:-1, 1:-1]          # inside felt: distance to the felt outline (border excluded by edge padding)
    ks = sorted(tgt); pts = [tgt[k] for k in ks]
    inside = lambda p: 0 <= p[0] < W and 0 <= p[1] < H
    onfelt = [table[int(p[1]), int(p[0])] if inside(p) else True for p in pts]
    reached = any((not f) or dist_out[int(p[1]), int(p[0])] <= 1.5 * r for p, f in zip(pts, onfelt) if inside(p))
    outd = distance_transform_edt(~pad)[1:-1, 1:-1]
    run = deep = 0
    for p, f in zip(pts, onfelt):
        run = run + 1 if (not f and inside(p) and outd[int(p[1]), int(p[0])] > r) else 0
        if run >= 2: deep = 1
    run = through = 0
    for f in onfelt:
        run = run + 1 if not f else 0
        if run >= 2: through = 1
    turns, last = 0, None
    for i in range(3, len(ks), 3):
        if ks[i] - ks[i - 3] != 3: continue
        d = pts[i] - pts[i - 3]
        if np.linalg.norm(d) < .3 * r: continue
        d = d / np.linalg.norm(d)
        if last is not None and d @ last < np.cos(np.radians(45)): turns += 1
        last = d
    sp = {ks[i]: np.linalg.norm(pts[i] - pts[i - 1]) / r for i in range(1, len(ks)) if ks[i] - ks[i - 1] == 1}
    launched = next((k for k, p in zip(ks, pts) if np.linalg.norm(p - pts[0]) > 2 * r), None) if pts else None
    speedups = sum(1 for k in sp if launched is not None and k > launched and k - 1 in sp and sp[k] - sp[k - 1] > .5)
    # non-struck balls 
    mv = np.array(c.get('moving_uv') or [], float).reshape(-1, 2); P0 = dets[0]
    keep = [np.linalg.norm(p - tgt[0]) > 1e-6 if tgt else True for p in P0]
    ref = P0[keep] if len(P0) else P0
    if len(ref) and len(mv): ref = ref[[np.linalg.norm(mv - q, axis=1).min() > 1.5 * r for q in ref]]
    drift = 0.0
    for P in dets[1:]:
        if len(ref) and len(P):
            cost = np.linalg.norm(ref[:, None] - P[None], axis=2); i, j = linear_sum_assignment(cost)
            drift = max(drift, float(np.median(cost[i, j])))
    row = dict(method=c['method'], scene=c['scene'], view=c['view'], seed=c.get('seed', 0), frames=n, balls_frame0=len(P0),
               count_events=ev, target_lost_inframe=lost, reached_cushion=int(reached), through_cushion=through, through_cushion_deep=deep, target_turns=turns,
               speedups=speedups, nontarget_drift_r=round(drift / r, 3))
    row['pass_count'] = int(ev == 0); row['pass_track'] = int(lost == 0); row['pass_cushion'] = '' if not reached else int(not through)
    row['pass_cushion_deep'] = '' if not reached else int(not deep); row['pass_still'] = int(drift / r <= .1); row['pass_speed'] = int(speedups == 0)
    rows.append(row); print(row, flush=True)
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
