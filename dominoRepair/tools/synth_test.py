"""合成測試場景（已知幾何）：用官方起始圖最前面兩張骨牌，做出「倒下 → 糊掉/縮小」的影片，
附上真值 tracks。用來驗證 evaluate.py / repair.py 的幾何與遮罩邏輯（不需 GPU）。

  python synth_test.py --out_dir <dir>
輸出：synth_degraded.mp4（模擬 Goal Force 的失真）、synth_clean.mp4（真值）、synth_tracks.npz
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GF, domino_region, table_roi, write_video  # noqa: E402
from common import save_tracks  # noqa: E402

IMG = os.path.join(GF, "datasets/examples/multi-object-collision/images/_ballthendominos.png")
BOXES = [(412, 326, 26, 75), (447, 323, 31, 75)]   # x, y, w, h（最前排兩張，可用顏色分開）
FALL = [(6, 16), (14, 24)]                          # 每張骨牌倒下的起訖幀


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--T", type=int, default=41)
    args = ap.parse_args()
    im = cv2.cvtColor(cv2.imread(IMG), cv2.COLOR_BGR2RGB)
    reg = domino_region(im, table_roi(im.shape)) > 0
    H, W = im.shape[:2]
    masks0 = []
    hole = np.zeros((H, W), np.uint8)
    for (x, y, w, h) in BOXES:
        m = np.zeros((H, W), bool)
        m[y:y + h, x:x + w] = reg[y:y + h, x:x + w]
        # 近處骨牌正面在陰影裡，顏色遮罩只抓到邊緣 → 用凸包補滿
        pts = cv2.findNonZero(m.astype(np.uint8))
        hull = cv2.convexHull(pts)
        mm = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(mm, hull, 1)
        m = mm > 0
        masks0.append(m)
        hole[y - 4:y + h + 6, x - 4:x + w + 6] = 1   # 整個 bbox（含陰影、點數）都補掉
    bg = cv2.inpaint(im, hole, 15, cv2.INPAINT_TELEA)

    T, N = args.T, len(BOXES)
    clean, degraded = [], []
    tracks_clean = np.zeros((T, N, H, W), bool)
    tracks_deg = np.zeros((T, N, H, W), bool)
    for t in range(T):
        fc = bg.copy().astype(np.float32)
        fd = bg.copy().astype(np.float32)
        for i, (x, y, w, h) in enumerate(BOXES):
            s, e = FALL[i]
            p = np.clip((t - s) / (e - s), 0, 1)
            ang = -90 * p                       # 往右倒（繞右下角旋轉）
            pivot = (float(x + w), float(y + h))
            M = cv2.getRotationMatrix2D(pivot, ang, 1.0)
            M[1, 2] += 0
            # 透視：倒下後在畫面上變扁（往桌面方向壓縮）
            S = np.array([[1, 0, 0], [0, 1 - 0.45 * p, (0.45 * p) * pivot[1]]], np.float32)
            A = np.vstack([M, [0, 0, 1]])
            A = (np.vstack([S, [0, 0, 1]]) @ A)[:2]
            spr = cv2.warpAffine(im, A, (W, H), flags=cv2.INTER_CUBIC)
            am = cv2.warpAffine(masks0[i].astype(np.float32), A, (W, H), flags=cv2.INTER_LINEAR)
            a = am[..., None]
            fc = fc * (1 - a) + spr * a
            tracks_clean[t, i] = am > 0.5
            # 失真：倒下後越來越糊、越來越小（模擬 Goal Force 骨牌糊掉/消失）
            q = np.clip((t - e) / 12.0, 0, 1)
            if q > 0:
                k = 1 + 2 * int(6 * q)
                spr_d = cv2.GaussianBlur(spr, (k, k), 0)
                shrink = 1 - 0.75 * q
                cy, cx = np.argwhere(am > 0.5).mean(0)
                Sh = cv2.getRotationMatrix2D((float(cx), float(cy)), 0, shrink)
                spr_d = cv2.warpAffine(spr_d, Sh, (W, H))
                am_d = cv2.warpAffine(am, Sh, (W, H))
                am_d = cv2.GaussianBlur(am_d, (k, k), 0)
            else:
                spr_d, am_d = spr, am
            ad = am_d[..., None]
            fd = fd * (1 - ad) + spr_d * ad
            tracks_deg[t, i] = am_d > 0.5
        clean.append(fc.clip(0, 255).astype(np.uint8))
        degraded.append(fd.clip(0, 255).astype(np.uint8))
    os.makedirs(args.out_dir, exist_ok=True)
    write_video(os.path.join(args.out_dir, "synth_clean.mp4"), clean)
    write_video(os.path.join(args.out_dir, "synth_degraded.mp4"), degraded)
    save_tracks(os.path.join(args.out_dir, "synth_tracks_clean.npz"), tracks_clean, np.stack(masks0))
    save_tracks(os.path.join(args.out_dir, "synth_tracks_degraded.npz"), tracks_deg, np.stack(masks0))
    print("synthetic scene written to", args.out_dir)


if __name__ == "__main__":
    main()
