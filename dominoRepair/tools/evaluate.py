"""骨牌影片評分。

輸入：影片 + 該影片的 tracks（track.py 產生）。可選：參考影片的 tracks（通常是 Goal Force 原版），
用來檢查修復有沒有改變倒塌順序與終態。

每張骨牌每幀的幾何特徵（由遮罩算）：
  area_ratio  面積 / 第 0 幀面積
  h_ratio     bbox 高 / 第 0 幀 bbox 高（直立骨牌倒下後會變矮）
  rect        面積 / 最小外接矩形面積（剛體骨牌投影接近四邊形，融化或糊掉時變低）
狀態：
  lost        area_ratio < 0.2（消失）
  fallen      h_ratio < 0.65 或長軸方向偏離第 0 幀 > 40°
  deformed    非 lost 且 solidity < 0.8 × 第 0 幀（不規則、融化、裂開），或 area_ratio > 2.5（膨脹）；
              停住之後面積超出停住時的 [0.6, 1.5] 倍或和停住遮罩 IoU < 0.5（縮小、長大變形、自己移動）

指標：
  n_init / n_final_ok     第 0 幀骨牌數 / 終幀完整（非 lost、非 deformed）的骨牌數
  deform_rate             倒下之後的 (骨牌,幀) 裡，lost 或 deformed 的比例
  fall_order_tau          與參考影片的倒下時間 Kendall τ（兩邊都倒下的骨牌）
  final_state_agree       終幀 fallen/standing 與參考一致的比例
  pips_ratio_final        終幀偵測到的點數 / 第 0 幀點數（外觀完整度代理）
  sharp_ratio_final       終幀骨牌區域清晰度 / 第 0 幀
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video, detect_pips, sharpness, domino_region, table_roi  # noqa: E402
from common import load_tracks  # noqa: E402


def geom(mask):
    if mask.sum() >= 5:   # 補洞（點數、陰影），讓剛體骨牌的 rect 接近 1
        mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0
    ys, xs = np.nonzero(mask)
    if len(xs) < 5:
        return None
    pts = np.stack([xs, ys], 1).astype(np.float32)
    (cx, cy), (rw, rh), ang = cv2.minAreaRect(pts)
    long_ang = ang if rw >= rh else ang + 90.0
    hull = cv2.convexHull(pts)
    return dict(area=len(xs), h=float(ys.max() - ys.min() + 1), w=float(xs.max() - xs.min() + 1),
                rect=float(len(xs) / max(1.0, rw * rh)), solid=float(len(xs) / max(1.0, cv2.contourArea(hull) + 1)), cx=float(cx), cy=float(cy), long_ang=float(long_ang))


def ang_diff(a, b):
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def per_domino_states(masks, init_masks):
    T, N = masks.shape[:2]
    g0 = [geom(m) for m in init_masks]
    st = {k: np.zeros((T, N), bool) for k in ("lost", "fallen", "deformed")}
    for t in range(T):
        for i in range(N):
            if g0[i] is None:
                continue
            g = geom(masks[t, i])
            if g is None or g["area"] < 0.2 * g0[i]["area"]:
                st["lost"][t, i] = True
                continue
            h_ratio = g["h"] / g0[i]["h"]
            st["fallen"][t, i] = h_ratio < 0.65 or ang_diff(g["long_ang"], g0[i]["long_ang"]) > 40
            # 不用 rect：倒下的骨牌斜看是平行四邊形，rect 本來就會掉。用凸性（solidity）：剛體投影是凸的
            st["deformed"][t, i] = g["solid"] < 0.8 * g0[i]["solid"] or g["area"] > 2.5 * g0[i]["area"]
    # lost 的骨牌視為「狀態未知」，倒下判斷沿用前一幀
    for i in range(N):
        for t in range(1, T):
            if st["lost"][t, i]:
                st["fallen"][t, i] = st["fallen"][t - 1, i]
    return add_shrink_deform(masks, st)


def settle_times(masks, st, ft, ang_tol=4.0, move_tol=3.0, h_tol=0.15):
    """倒下後第一次「停住」的幀：之後 2 幀長軸角度變化 < ang_tol、質心移動 < move_tol、高度變化 < h_tol。"""
    T, N = masks.shape[:2]
    out = np.full(N, -1)
    for i in range(N):
        if ft[i] < 0:
            continue
        gs = {}
        for t in range(ft[i], T):
            gs[t] = geom(masks[t, i])
        for t in range(ft[i], T - 2):
            g = gs[t]
            if g is None or st["lost"][t, i]:
                continue
            ok = True
            for k in (1, 2):
                g2 = gs[t + k]
                if g2 is None or ang_diff(g["long_ang"], g2["long_ang"]) > ang_tol or \
                        np.hypot(g["cx"] - g2["cx"], g["cy"] - g2["cy"]) > move_tol or \
                        abs(g2["h"] - g["h"]) > h_tol * g["h"]:
                    ok = False
                    break
            if ok:
                out[i] = t
                break
    return out


def add_shrink_deform(masks, st, lo=0.6, hi=1.5, iou_min=0.5):
    """停住之後骨牌不該再變：面積超出停住時的 [lo, hi] 倍（縮小/融化/長大變形），
    或和停住時的遮罩 IoU < iou_min（自己移動、站回來）→ 算 deformed。"""
    ft = fall_times(st["fallen"])
    stt = settle_times(masks, st, ft)
    for i in range(masks.shape[1]):
        if stt[i] < 0:
            continue
        m0 = masks[stt[i], i]
        a0 = m0.sum()
        for t in range(stt[i], masks.shape[0]):
            if st["lost"][t, i]:
                continue
            m = masks[t, i]
            a = m.sum()
            iou = (m & m0).sum() / max(1, (m | m0).sum())
            if a < lo * a0 or a > hi * a0 or iou < iou_min:
                st["deformed"][t, i] = True
    st["settle"] = stt
    return st


def rest_bad(st, T, min_bad=3):
    """每張骨牌是否「靜止後持續壞掉」：停住之後壞掉（lost/deformed）的幀 ≥ 一半，或最後 3 幀都壞掉。
    倒下途中被鄰居遮住、或 SAM2 在疊在一起的骨牌間短暫跳動造成的遮罩變化，都不算。"""
    bad = st["lost"] | st["deformed"]
    N = bad.shape[1]
    out = np.zeros(N, bool)
    for i in range(N):
        s = st["settle"][i]
        if s >= 0 and bad[s:, i].sum() >= min_bad and bad[s:, i].mean() >= 0.5:
            out[i] = True
        if bad[T - 3:, i].all():
            out[i] = True
    return out


def fall_times(fallen, hold=3):
    T, N = fallen.shape
    out = np.full(N, -1)
    for i in range(N):
        for t in range(T - hold + 1):
            if fallen[t:t + hold, i].all():
                out[i] = t
                break
    return out


def kendall_tau(a, b):
    n = len(a)
    if n < 2:
        return float("nan")
    c = d = 0
    for i in range(n):
        for j in range(i + 1, n):
            s = np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
            c += s > 0
            d += s < 0
    return float((c - d) / max(1, c + d))


def evaluate(video, tracks, ref_tracks=None):
    frames, _ = read_video(video)
    masks, init = load_tracks(tracks)
    T = min(len(frames), masks.shape[0])
    masks = masks[:T]
    st = per_domino_states(masks, init)
    ft = fall_times(st["fallen"])
    N = masks.shape[1]

    after_fall = np.zeros_like(st["fallen"])
    for i in range(N):
        if ft[i] >= 0:
            after_fall[ft[i]:, i] = True
    bad = st["lost"] | st["deformed"]
    roi = table_roi(frames[0].shape)
    pips0 = len(detect_pips(frames[0], roi))
    pipsT = len(detect_pips(frames[T - 1], roi))
    sh0 = sharpness(frames[0], domino_region(frames[0], roi))
    shT = sharpness(frames[T - 1], domino_region(frames[T - 1], roi))
    pips_curve = [len(detect_pips(frames[t], roi)) for t in range(0, T, 4)]

    res = dict(
        video=os.path.basename(video), T=T, n_init=int(N),
        n_fell=int((ft >= 0).sum()),
        n_final_ok=int((~bad[T - 1]).sum()),
        n_final_lost=int(st["lost"][T - 1].sum()),
        deform_rate=float(bad[after_fall].mean()) if after_fall.any() else 0.0,
        rest_deform_rate=float(np.mean([bad[st["settle"][i]:, i].mean() for i in range(N) if st["settle"][i] >= 0]))
        if (st["settle"] >= 0).any() else 0.0,
        n_rest_bad=int(rest_bad(st, T).sum()),
        deform_rate_all=float(bad.mean()),
        pips0=pips0, pipsT=pipsT, pips_ratio_final=pipsT / max(1, pips0),
        sharp_ratio_final=shT / max(1e-6, sh0),
        pips_curve=pips_curve,
        fall_times=ft.tolist(),
    )
    # 局部外觀：只看「倒下骨牌的靜止位置」附近（參考 tracks 的靜止遮罩，沒有參考就用自己的）
    reg_masks, reg_st = masks, st
    if ref_tracks:
        _rm, _ri = load_tracks(ref_tracks)
        if _ri.shape[0] == N:
            reg_masks = _rm[:T]
            reg_st = per_domino_states(reg_masks, _ri)
    region = np.zeros(frames[0].shape[:2], np.uint8)
    for i, t_rest in enumerate(reg_st["settle"]):
        if t_rest >= 0:
            region |= reg_masks[t_rest, i].astype(np.uint8)
    region = cv2.dilate(region, np.ones((9, 9), np.uint8)) > 0
    if region.any():
        res["fallen_region_px"] = int(region.sum())
        res["fallen_pips_final"] = len(detect_pips(frames[T - 1], region))
        res["fallen_sharp_final"] = sharpness(frames[T - 1], region.astype(np.uint8))
        cm = domino_region(frames[T - 1]) > 0
        res["fallen_cream_frac_final"] = float((cm & region).sum() / region.sum())
    if ref_tracks:
        rmasks, rinit = load_tracks(ref_tracks)
        if rinit.shape[0] == N:
            rst = per_domino_states(rmasks[:T], rinit)
            rft = fall_times(rst["fallen"])
            both = (ft >= 0) & (rft >= 0)
            res["fall_order_tau"] = kendall_tau(ft[both], rft[both])
            res["fall_time_mae"] = float(np.abs(ft[both] - rft[both]).mean()) if both.any() else float("nan")
            res["final_state_agree"] = float((st["fallen"][T - 1] == rst["fallen"][T - 1]).mean())
            res["fell_agree"] = float(((ft >= 0) == (rft >= 0)).mean())
        else:
            res["ref_warning"] = f"ref has {rinit.shape[0]} dominoes, this has {N}; use track.py --init"
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--ref_tracks", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    res = evaluate(args.video, args.tracks, args.ref_tracks)
    s = json.dumps(res, indent=1)
    print(s)
    if args.out:
        with open(args.out, "w") as f:
            f.write(s)


if __name__ == "__main__":
    main()
