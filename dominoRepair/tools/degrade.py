"""有真值的瑕疵基準：在 Goal Force 原版影片上，對「已經倒下且靜止」的骨牌加上 Goal Force 常見的失真，
原版就是真值。用來量化偵測（找不找得到）與修復（像素離真值多近）。

失真類型（從 onset 開始，6 幀內漸進到最強，之後維持）：
  blur    糊掉：高斯模糊
  melt    融化：往下塌、變寬、變糊，原本位置露出背景
  vanish  消失：淡出成背景
  smear   點數抹掉：中值濾波（形狀還在，但點數不見）

  python degrade.py --video orig.mp4 --tracks orig_tracks.npz --kind blur --out_dir <dir> [--n 3]
輸出：<kind>.mp4、<kind>_gt.json（哪些骨牌、哪一幀開始、區域）
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video, write_video, load_tracks  # noqa: E402
from detect import detect, _region  # noqa: E402

RAMP = 6


def background(frame, R):
    m = cv2.dilate(R.astype(np.uint8), np.ones((9, 9), np.uint8)) * 255
    return cv2.inpaint(frame, m, 7, cv2.INPAINT_TELEA)


def degrade_one(frames, R, onset, kind):
    T = len(frames)
    rest = frames[onset - 1]
    bg = background(rest, R)
    ys, xs = np.nonzero(R)
    cx, by = xs.mean(), ys.max()
    Rf = cv2.GaussianBlur(R.astype(np.float32), (7, 7), 0)[..., None]
    for u in range(onset, T):
        a = min(1.0, (u - onset + 1) / RAMP)
        f = frames[u].astype(np.float32)
        if kind == "blur":
            s = 0.5 + 5.5 * a
            g = cv2.GaussianBlur(frames[u], (0, 0), s).astype(np.float32)
            frames[u] = (g * Rf + f * (1 - Rf)).clip(0, 255).astype(np.uint8)
        elif kind == "smear":
            k = 3 + 2 * int(round(4 * a))
            g = cv2.medianBlur(frames[u], k).astype(np.float32)
            frames[u] = (g * Rf + f * (1 - Rf)).clip(0, 255).astype(np.uint8)
        elif kind == "vanish":
            fb = f * (1 - Rf) + bg.astype(np.float32) * Rf
            frames[u] = (f * (1 - a) + fb * a).clip(0, 255).astype(np.uint8)
        elif kind == "melt":
            # 先把骨牌挖掉（背景），再把骨牌層往下塌 + 變寬 + 變糊貼回去
            base = f * (1 - Rf) + bg.astype(np.float32) * Rf
            sx, sy = 1 + 0.35 * a, 1 - 0.5 * a
            M = np.float32([[sx, 0, cx * (1 - sx)], [0, sy, by * (1 - sy)]])
            H, W = R.shape
            layer = cv2.warpAffine(rest, M, (W, H), flags=cv2.INTER_LINEAR)
            layer = cv2.GaussianBlur(layer, (0, 0), 0.5 + 2.5 * a).astype(np.float32)
            alpha = cv2.warpAffine(Rf[..., 0], M, (W, H))[..., None]
            alpha = cv2.GaussianBlur(alpha, (0, 0), 1 + 2 * a)[..., None] if alpha.ndim == 2 else \
                cv2.GaussianBlur(alpha[..., 0], (0, 0), 1 + 2 * a)[..., None]
            frames[u] = (layer * alpha + base * (1 - alpha)).clip(0, 255).astype(np.uint8)
    return frames


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--kind", required=True, choices=["blur", "melt", "vanish", "smear"])
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--delay", type=int, default=4, help="靜止後幾幀開始失真")
    ap.add_argument("--min_frames", type=int, default=12, help="失真至少要持續幾幀")
    args = ap.parse_args()
    frames, fps = read_video(args.video)
    masks, init = load_tracks(args.tracks)
    T = min(len(frames), masks.shape[0])
    frames = [f.copy() for f in frames[:T]]
    recs = [r for r in detect(frames, masks, init) if r["rest"] >= 0 and r["type"] is None
            and r["rest"] + args.delay <= T - args.min_frames]
    # 挑不相鄰的骨牌（區域不重疊），靜止早的優先
    recs.sort(key=lambda r: r["rest"])
    chosen, union = [], np.zeros(masks.shape[2:], bool)
    for r in recs:
        R = _region(masks[r["rest"], r["id"]], 4)
        if (R & cv2.dilate(union.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)).any():
            continue
        chosen.append((r, R))
        union |= R
        if len(chosen) == args.n:
            break
    gt = []
    for r, R in chosen:
        onset = r["rest"] + args.delay
        frames = degrade_one(frames, R, onset, args.kind)
        gt.append(dict(id=r["id"], rest=r["rest"], onset=onset, kind=args.kind))
    os.makedirs(args.out_dir, exist_ok=True)
    write_video(os.path.join(args.out_dir, f"{args.kind}.mp4"), frames, fps, quality=10)
    np.save(os.path.join(args.out_dir, f"{args.kind}_gtregion.npy"), np.packbits(union))
    json.dump(dict(kind=args.kind, source=os.path.basename(args.video), dominoes=gt, shape=list(union.shape)),
              open(os.path.join(args.out_dir, f"{args.kind}_gt.json"), "w"), indent=1)
    print(f"[degrade] {args.kind}: {gt}")


if __name__ == "__main__":
    main()
