"""用 SAM2 追蹤施力點上的物體，存每幀的中心和面積（之後用來算驗證分數）。"""
import csv, glob, sys, json, os, tempfile, shutil
import cv2, numpy as np, torch
sys.path.insert(0, 'tools'); from common import read_video; from track import SAM2_CFG, SAM2_CKPT
from sam2.build_sam import build_sam2_video_predictor
STEP = 3
dev = sys.argv[1] if len(sys.argv) > 1 else 'cuda'
pred = build_sam2_video_predictor(SAM2_CFG, SAM2_CKPT, device=dev)
T = 'experiments/11_two_turn'; OUT = 'experiments/12_verify/tracks.json'
out = json.load(open(OUT)) if os.path.exists(OUT) else {}

def track(path, x, y):
    fr = [np.asarray(f) for f in read_video(path)[0]]; idx = sorted(set(list(range(0, len(fr), STEP)) + [len(fr) - 1]))
    tmp = tempfile.mkdtemp(prefix='sam2_v_')
    try:
        for i, k in enumerate(idx):
            cv2.imwrite(f'{tmp}/{i:05d}.jpg', cv2.cvtColor(fr[k], cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        res = []
        with torch.inference_mode(), torch.autocast(dev, dtype=torch.bfloat16, enabled=dev == 'cuda'):
            st = pred.init_state(video_path=tmp, offload_video_to_cpu=True, offload_state_to_cpu=True)
            pred.add_new_points_or_box(st, frame_idx=0, obj_id=0, points=np.array([[x, y]], np.float32), labels=np.array([1], np.int32))
            for fi, ids, logits in pred.propagate_in_video(st):
                m = (logits[0, 0] > 0).cpu().numpy(); a = int(m.sum())
                if a:
                    ys, xs = np.nonzero(m); lab = cv2.cvtColor(fr[idx[fi]], cv2.COLOR_RGB2LAB)[m].astype(np.float32); res.append([idx[fi], a, float(xs.mean()), float(ys.mean()), int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] + [float(x) for x in lab.mean(0)] + [float(x) for x in lab.std(0)])
                else:
                    res.append([idx[fi], 0, -1, -1, -1, -1, -1, -1, 0, 0, 0, 0, 0, 0])
            pred.reset_state(st)
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

for r in csv.DictReader(open(f'{T}/judge.csv')):
    for v, key in (('', 'direct_ok'), ('L1', 'L1_ok')):
        n, t, s = r['scene'], 't' + r['turn'], r['seed']; k = f'{n}|{t}|{v or "direct"}|{s}'
        if k in out: continue
        c = list(csv.DictReader(open(f'{T}/inputs/{n}_{t}{v}.csv')))[0]
        g = glob.glob(f'{T}/gf_outputs/*_{n}_{t}{v}__*seed_{s}.mp4')
        if not g: continue
        out[k] = dict(ok=int(r[key]), x=float(c['target_coordx']), y=float(c['target_coordy']), angle=float(c['target_indirect_force_angle']), tr=track(g[0], float(c['target_coordx']), float(c['target_coordy'])))
        json.dump(out, open(OUT, 'w')); print(k, out[k]['ok'], out[k]['tr'][0][:4], out[k]['tr'][-1][:4], flush=True)
