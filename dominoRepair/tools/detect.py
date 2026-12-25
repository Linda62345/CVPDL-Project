"""以像素為依據的骨牌瑕疵偵測（取代只看遮罩形狀的 rest_bad）。

為什麼：舊的偵測只看 SAM2 遮罩形狀。骨牌疊在一起時遮罩會在鄰居之間交換，
「停住」也判斷得太早（骨牌還在動），結果把正常的骨牌當成壞掉去修，反而修壞。

Goal Force 的鏡頭是固定的，所以：
  1. 靜止（rest）：骨牌倒下後，它所在區域的像素連續 K 幀幾乎不變（< still_thr 灰階）。
     只用遮罩決定「看哪裡」，靜止與否由像素決定 → SAM2 遮罩交換不影響。
  2. 瑕疵（defect）：靜止之後，同一區域的像素又持續改變（糊掉、融化、消失），
     而且不是被其他還在動的骨牌擋住／撞到。物理上靜止的物體不該再改變外觀。
  3. 形狀瑕疵（shape）：靜止時的輪廓不像剛體骨牌（凸性太低 = 融成一團），或比原本大太多（膨脹）。
     這類在倒下過程中就壞掉，沒有「好的靜止畫面」可以沿用，交給 VACE 生成修復。

  python detect.py --video v.mp4 --tracks v_tracks.npz [--out defects.json]
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video, load_tracks, detect_pips, sharpness  # noqa: E402
from evaluate import per_domino_states, fall_times, geom  # noqa: E402

STILL_THR = 3.0     # 靜止：區域平均灰階變化 <（雜訊約 1）
STILL_K = 3         # 連續幾幀不變才算靜止
CHANGE_PX = 25      # 單一像素灰階變化 > 這個值算「變了」
CHANGE_FRAC = 0.15  # 區域內變了的像素比例 > 這個值算這一幀有瑕疵
MIN_RUN = 3         # 瑕疵至少持續幾幀


def _gray(frames):
    return [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32) for f in frames]


def _region(mask, r=3):
    return cv2.dilate(mask.astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0


def moving_flags(gray, masks):
    """mv[t, j]：骨牌 j 在第 t 幀是否正在動。"""
    T, N = masks.shape[:2]
    mv = np.zeros((T, N), bool)
    for t in range(1, T):
        for j in range(N):
            m = masks[t, j] | masks[t - 1, j]
            if m.sum() >= 10:
                # 要「真的在動」：像素變了，而且遮罩本身也移動/變形了（IoU < 0.9）。
                # 只有像素變、遮罩沒動 = 這張骨牌沒動，是旁邊的瑕疵滲進它的遮罩，不能當成正常遮擋
                iou = (masks[t, j] & masks[t - 1, j]).sum() / max(1, m.sum())
                mv[t, j] = np.abs(gray[t][m] - gray[t - 1][m]).mean() > STILL_THR and iou < 0.9
    return mv


def occluders(masks, mv, t, i, r=2):
    """第 t 幀「除了 i 以外、正在動的骨牌」的區域：這些地方像素改變是正常的（被擋住、被撞到）。"""
    out = np.zeros(masks.shape[2:], bool)
    for j in np.nonzero(mv[t])[0]:
        if j != i:
            out |= _region(masks[t, j], r)
    return out


def rest_frame(gray, masks, i, start):
    T = len(gray)
    for t in range(max(0, start), T - STILL_K):
        if masks[t, i].sum() < 10:
            continue
        R = _region(masks[t, i])
        if all(np.abs(gray[t + k][R] - gray[t][R]).mean() < STILL_THR for k in range(1, STILL_K + 1)):
            return t
    return -1


def detect(frames, masks, init, static_ids=()):
    """static_ids：一開始就已經倒下、應該保持靜止的骨牌（子題 2 的 A 組），從第 0 幀起找靜止。"""
    T = min(len(frames), masks.shape[0])
    frames, masks = frames[:T], masks[:T]
    gray = _gray(frames)
    st = per_domino_states(masks, init)
    ft = fall_times(st["fallen"])
    for i in static_ids:
        ft[i] = 0
    mv = moving_flags(gray, masks)
    N = masks.shape[1]
    out = []
    for i in range(N):
        g0 = geom(init[i])
        if g0 is None or ft[i] < 0:
            continue
        r = 0 if (i in static_ids and masks[0, i].sum() >= 10) else rest_frame(gray, masks, i, ft[i])
        rec = dict(id=i, fall=int(ft[i]), rest=int(r), type=None, onset=-1)
        if r < 0:
            rec["note"] = "never at rest (still moving at video end)"
            out.append(rec)
            continue
        R = _region(masks[r, i])
        # 1. 靜止後外觀改變
        frac = np.zeros(T)
        for u in range(r + 1, T):
            valid = R & ~occluders(masks, mv, u, i)
            if valid.sum() < 0.3 * R.sum():      # 大部分被正在動的骨牌擋住 → 不判斷
                continue
            frac[u] = (np.abs(gray[u][valid] - gray[r][valid]) > CHANGE_PX).mean()
        bad = frac > CHANGE_FRAC
        onset = -1
        for u in range(r + 1, T):
            run = bad[u:]
            if bad[u] and (bad[u:u + MIN_RUN].all() or (len(run) < MIN_RUN and run.all())) and run.mean() >= 0.5:
                onset = u
                break
        rec["max_change_frac"] = round(float(frac.max()), 3)
        if onset >= 0:
            rec.update(type="post_rest", onset=int(onset))
            m_r = R.astype(np.uint8)
            rec["sharp_ratio_end"] = round(sharpness(frames[-1], m_r) / max(1e-6, sharpness(frames[r], m_r)), 3)
            rec["pips_rest"] = len(detect_pips(frames[r], R))
            rec["pips_end"] = len(detect_pips(frames[-1], R))
        # 2. 靜止時的形狀不像剛體骨牌
        gr = geom(masks[r, i])
        if rec["type"] is None and gr is not None:
            if gr["solid"] < 0.75 * g0["solid"]:
                rec.update(type="shape", onset=int(ft[i]), reason=f"solidity {gr['solid']:.2f} vs {g0['solid']:.2f}")
            elif gr["area"] > 1.6 * g0["area"]:
                rec.update(type="shape", onset=int(ft[i]), reason=f"area x{gr['area'] / g0['area']:.2f}")
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--static_ids", type=int, nargs="*", default=[])
    args = ap.parse_args()
    frames, _ = read_video(args.video)
    masks, init = load_tracks(args.tracks)
    recs = detect(frames, masks, init, args.static_ids)
    flagged = [r for r in recs if r["type"]]
    res = dict(video=os.path.basename(args.video), n_fallen=len(recs), n_at_rest=sum(r["rest"] >= 0 for r in recs),
               flagged=[r["id"] for r in flagged], dominoes=recs)
    s = json.dumps(res, indent=1)
    if args.out:
        open(args.out, "w").write(s)
    print(f"[detect] fallen {res['n_fallen']}, at rest {res['n_at_rest']}, flagged {res['flagged']}")
    for r in flagged:
        print("   ", r)


if __name__ == "__main__":
    main()
