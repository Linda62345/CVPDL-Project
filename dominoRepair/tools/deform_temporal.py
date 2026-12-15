"""第三層（原型 B）：逐幀看每個追蹤物體的外觀有沒有「突然跳掉」。
相鄰取樣幀（間隔 step 幀）用 DINOv2 patch 配對算相似度；動作造成的變化是漸進的，變成別的東西會在某一步突然掉下去。
  python deform_temporal.py --tracks t.npz --videos v1.mp4 ... --out_dir dir
"""
import argparse, json, os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deform import Feat, crop, patch_mask, patch_score, MIN_PIX  # noqa: E402
from extras_track import load_tracks  # noqa: E402
from track_memory import load_frames  # noqa: E402

AREA_JUMP, SOLID = 1.3, 0.85


def solid(m):
    """最大連通塊佔整個遮罩的比例。"""
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
    return st[1:, cv2.CC_STAT_AREA].max() / m.sum() if n > 1 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", required=True); ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out_dir", required=True); ap.add_argument("--step", type=int, default=4)
    a = ap.parse_args(); os.makedirs(a.out_dir, exist_ok=True)
    masks, ids, turn_end = load_tracks(a.tracks)
    frames, _ = load_frames(a.videos, a.step)
    F = Feat(); out, drops = {}, []
    for j, oid in enumerate(ids):
        ts = [t for t in range(len(frames)) if masks[t, j].sum() >= MIN_PIX]
        cs = [crop(frames[t], masks[t, j]) for t in ts]
        if len(cs) < 2:
            continue
        ps = np.concatenate([F(cs[i:i + 32])[1] for i in range(0, len(cs), 32)])
        pm = [patch_mask(c) for c in cs]
        sc = []
        for i in range(1, len(cs)):
            if ts[i] - ts[i - 1] != 1:
                continue
            if min(solid(masks[ts[i - 1], j]), solid(masks[ts[i], j])) < SOLID:   # 遮罩碎成好幾塊（多半是背景） → 不比
                continue
            r = masks[ts[i], j].sum() / masks[ts[i - 1], j].sum()
            if not (1 / AREA_JUMP <= r <= AREA_JUMP):   # 遮罩面積突然變很多 → 是追蹤跳掉，不是物體變了
                continue
            s = patch_score(ps[i - 1], pm[i - 1], ps[i], pm[i])
            if s is not None:
                sc.append((s, ts[i], cs[i - 1], cs[i]))
        if not sc:
            continue
        out[int(oid)] = [(round(s, 3), t) for s, t, *_ in sc]
        s, t, c0, c1 = min(sc, key=lambda x: x[0])
        drops.append((s, int(oid), t, c0, c1))
    json.dump(out, open(os.path.join(a.out_dir, "temporal.json"), "w"))
    drops.sort(key=lambda x: x[0])
    rows = []
    for s, oid, t, c0, c1 in drops[:8]:
        turn = int(np.searchsorted(turn_end, t)) + 1
        print(f"[temporal] object {oid} turn {turn} sample {t}: drop to {s:.3f}")
        r = np.hstack([cv2.resize(c0, (128, 128)), cv2.resize(c1, (128, 128))]).copy()
        cv2.putText(r, f"#{oid} t{turn} f{t} {s:.2f}", (3, 14), 0, 0.42, (255, 255, 0), 1); rows.append(r)
    if rows:
        cv2.imwrite(os.path.join(a.out_dir, "temporal.jpg"), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))


if __name__ == "__main__":
    main()
