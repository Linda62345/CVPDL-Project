"""從一支 Goal Force 影片自動算出「連鎖停在哪、要重畫哪裡、第二個目標力放哪」，不用人看影片設參數。

  python auto_plan.py --video orig.mp4 --tracks tracks.npz --csv input.csv --out prefix
      --tracks：track.py 的輸出，只用第 0 幀的物件遮罩（init_masks）來知道「物件長什麼樣子」
      --csv   ：原本跑 Goal Force 的那一列輸入；輸出的 CSV 是它再加一列第二個目標力

輸出 prefix_mask.npy（給 --repaint_mask）、prefix.csv（給 --merge_rows --goal2_start）、prefix.json（算出來的數字）、prefix.jpg（檢查用的圖）。

做法（鏡頭固定）：
  1. 每個像素第一次改變的時間 tc（和第 1 幀比，持續 3 幀以上才算）。
  2. 鏈的範圍 C：顏色像第 0 幀物件的像素（用 init_masks 的顏色建模），所以沒被 SAM 切出來的骨牌也算進來。
     倒過的 = C 裡 tc>=0；沒倒的 U = C 裡從頭到尾沒變。
  3. 波前 = 每一幀「新變動的鏈像素」的重心；停住的時間 t_stall = 新變動像素數掉到平常的 35% 以下。
     影片還沒結束就停住、而且還有沒倒的 → 判定連鎖卡住。
  4. 重畫起點 = t_stall 往前 3 格 latent（12 幀）；重畫範圍 = 起點之後原片有變動的像素 ＋ 停住點附近 ＋ 沒倒的鏈（沿著鏈的距離除以波速，跟著波前打開）。
  5. 第二個目標力 = 沿著鏈往前第一段沒倒的物件，方向 = 鏈在那裡往前走的方向。
"""
import argparse
import csv
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_tracks, read_video  # noqa: E402
from regen import HL, TL, WL, lat_t  # noqa: E402

LEAD = 12          # 重畫起點比停住的時間早幾幀（3 格 latent）
FREE = 1.5         # 停住點周圍幾個物件高度以內，從起點就放開
OPEN_SPEED = 1.5   # 遮罩打開的速度 = 量到的波速 × 這個倍數（寧可早開：太晚開會擋住波）
GOAL_AT = 2.0      # 第二個目標力放在沿著鏈往前幾個物件高度的地方
EASE = (0.8, 0.93)


def first_change(V, thr=30):
    ch = np.abs(V.astype(np.int16) - V[1].astype(np.int16)).max(-1) > thr   # 第 0 幀可能畫了箭頭，用第 1 幀當基準
    sus = ch[:-2] & ch[1:-1] & ch[2:]
    return np.where(sus.any(0), sus.argmax(0), -1)


def chain_region(frame, init):
    lab = cv2.cvtColor(frame, cv2.COLOR_RGB2LAB).astype(np.float32)
    px = lab[init.any(0)]
    d = lab - np.median(px, 0)
    md = np.sqrt(np.einsum("hwi,ij,hwj->hw", d, np.linalg.inv(np.cov(px.T)), d))
    like = cv2.morphologyEx((md < 2.5).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    _, cc = cv2.connectedComponents(like)
    keep = np.unique(cc[init.any(0)])
    return np.isin(cc, keep[keep > 0])


def geodesic(cost, start_xy):
    from skimage.graph import MCP_Geometric
    mcp = MCP_Geometric(cost)
    geo, _ = mcp.find_costs([(int(round(start_xy[1])), int(round(start_xy[0])))])
    return geo


def plan(video, tracks, verbose=True):
    V = np.asarray(read_video(video)[0])
    T, H, W, _ = V.shape
    _, init = load_tracks(tracks)
    yy, xx = np.mgrid[:H, :W]
    tc = first_change(V)
    C = chain_region(V[1], init)
    U = cv2.morphologyEx((C & (tc < 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
    Fz = C & (tc >= 0)

    # 波前和停住的時間
    cnt = np.bincount(tc[Fz], minlength=T).astype(float)
    act = np.nonzero(cnt >= 60)[0]
    level = np.median(cnt[act[0]:act[-1] + 1][cnt[act[0]:act[-1] + 1] > 0])
    sm = np.convolve(cnt, np.ones(3) / 3, mode="full")[:T]              # sm[t] = mean(cnt[t-2..t])
    t_stall = int(np.nonzero(sm >= 0.35 * level)[0].max())
    front = {int(t): (xx[Fz & (tc == t)].mean(), yy[Fz & (tc == t)].mean()) for t in range(T) if cnt[t] >= 60 and t <= t_stall}
    ts = sorted(front)
    last = [t for t in ts if t >= t_stall - 4]
    ps = np.mean([front[t] for t in last], 0)
    # 波速：停住前 24 幀，波前重心走的距離對時間做線性回歸
    seg = [t for t in ts if t_stall - 24 <= t <= t_stall - 2]
    pts = np.array([front[t] for t in seg])
    dist = np.linalg.norm(pts - pts[0], axis=1)
    speed = float(np.polyfit(seg, dist, 1)[0])
    # 物件高度：停住點附近 3 個第 0 幀物件
    cen = np.array([[np.nonzero(m)[1].mean(), np.nonzero(m)[0].mean()] for m in init])
    hs = np.array([np.ptp(np.nonzero(m)[0]) + 1 for m in init])
    h = float(np.median(hs[np.argsort(np.linalg.norm(cen - ps, axis=1))[:3]]))
    reach = U.sum() / max(1.0, np.median(init.sum((1, 2))))
    stalled = bool(t_stall < T - 10 and reach >= 2)

    start = max(1, 4 * lat_t(max(1, t_stall - LEAD)) - 3)                 # 對齊到 latent 幀的第一個像素幀
    # 沿著鏈的距離：沒倒的鏈上成本 1，其他地方 6，倒過的鏈 30（不能從倒過的那一排抄捷徑）
    Ud = cv2.dilate(U.astype(np.uint8), np.ones((2 * int(0.3 * h) + 1,) * 2, np.uint8)) > 0
    cost = np.full((H, W), 6.0, np.float32)
    cost[Ud] = 1.0
    cost[cv2.dilate(Fz.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] = 30.0
    near = (xx - ps[0]) ** 2 + (yy - ps[1]) ** 2 <= (0.6 * h) ** 2
    cost[near] = 1.0
    geo = geodesic(cost, ps)

    # 遮罩
    after = np.abs(V[start:].astype(np.int16) - V[start - 1].astype(np.int16)).max(-1) > 30
    dyn = after.any(0)                                                    # 起點之後原片還在變的像素
    diff1 = (np.abs(V[start:].astype(np.int16) - V[1].astype(np.int16)).max(-1) > 30).any(0)
    dyn |= diff1 & ((xx - ps[0]) ** 2 + (yy - ps[1]) ** 2 <= (FREE * h) ** 2)   # 停住點附近：和開頭不一樣的都放開
    dyn = cv2.dilate(cv2.morphologyEx(dyn.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), np.ones((17, 17), np.uint8))
    room = cv2.dilate(U.astype(np.uint8), np.ones((2 * int(0.45 * h) + 1,) * 2, np.uint8)) > 0   # 沒倒的鏈＋倒下需要的空間
    t_open = start + np.maximum(0.0, geo - FREE * h) / (OPEN_SPEED * speed)
    m = np.zeros((TL, HL, WL), np.float32)
    dyn_l = cv2.resize(dyn, (WL, HL), interpolation=cv2.INTER_AREA) > 0
    m[lat_t(start):, dyn_l] = 1
    room_l = cv2.resize(room.astype(np.uint8), (WL, HL), interpolation=cv2.INTER_AREA) > 0
    open_l = cv2.resize(np.where(room, t_open, 1e6).astype(np.float32), (WL, HL), interpolation=cv2.INTER_NEAREST)
    for y, x in zip(*np.nonzero(room_l)):
        f = int(round(open_l[y, x]))
        if f < 4 * TL - 3:
            m[lat_t(f):, y, x] = 1
    for k, val in enumerate(EASE):
        if lat_t(start) + k < TL:
            m[lat_t(start) + k] = np.minimum(m[lat_t(start) + k], val)

    # 第二個目標力：沿著鏈往前 GOAL_AT 個物件高度的那一段沒倒的物件，方向 = 再往前一段的重心方向
    g0 = GOAL_AT * h
    band = U & (geo >= g0 - 0.3 * h) & (geo <= g0 + 0.3 * h)
    ahead = U & (geo >= g0 + 0.6 * h) & (geo <= g0 + 1.8 * h)
    tgt = np.array([xx[band].mean(), yy[band].mean()])
    nxt = np.array([xx[ahead].mean(), yy[ahead].mean()])
    ang = float(np.degrees(np.arctan2(-(nxt[1] - tgt[1]), nxt[0] - tgt[0])) % 360)

    info = dict(frames=T, stalled=stalled, t_stall=t_stall, stall_point=[round(float(ps[0])), round(float(ps[1]))], wave_speed=round(speed, 2),
                object_height=h, start=int(start), goal2_xy=[round(float(tgt[0])), round(float(tgt[1]))], goal2_angle=round(ang, 1),
                goal2_start=int(start + 3), mask_fraction=round(float((m > 0).mean()), 4), unfallen_objects=round(float(reach), 1))
    if verbose:
        print("[auto]", json.dumps(info, ensure_ascii=False))
    vis = cv2.cvtColor(V[1].copy(), cv2.COLOR_RGB2BGR)
    vis[U] = (0.5 * vis[U] + 0.5 * np.array([0, 255, 0])).astype(np.uint8)
    vis[Fz] = (0.5 * vis[Fz] + 0.5 * np.array([255, 0, 255])).astype(np.uint8)
    mp = cv2.resize(m.max(0), (W, H), interpolation=cv2.INTER_NEAREST) > 0
    cnts, _ = cv2.findContours(mp.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(vis, cnts, -1, (0, 255, 255), 2)
    for t in ts:
        cv2.circle(vis, (int(front[t][0]), int(front[t][1])), 2, (255, 255, 255), -1)
    cv2.circle(vis, (int(ps[0]), int(ps[1])), 7, (0, 0, 255), 2)
    e = tgt + 45 * np.array([np.cos(np.radians(ang)), -np.sin(np.radians(ang))])
    cv2.arrowedLine(vis, (int(tgt[0]), int(tgt[1])), (int(e[0]), int(e[1])), (0, 0, 255), 3, tipLength=0.35)
    return m, info, vis, dict(geo=geo, U=U, Fz=Fz, t_open=t_open, room=room)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--csv", help="原本的 Goal Force 輸入（取第一列）")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m, info, vis, _ = plan(a.video, a.tracks)
    np.save(a.out + "_mask.npy", m)
    cv2.imwrite(a.out + ".jpg", vis)
    json.dump(info, open(a.out + ".json", "w"), ensure_ascii=False, indent=1)
    if a.csv and info["stalled"]:
        rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
        r1 = rows[0]
        r2 = dict(r1)
        Hh = int(float(r1["height"]))
        r2["target_indirect_force_angle"] = info["goal2_angle"]
        r2["target_coordx"], r2["target_coordy"] = info["goal2_xy"][0], Hh - info["goal2_xy"][1]   # CSV 的 y 從下面算
        extra = " The chain reaction does not stop: it continues along the line and the remaining standing ones topple one after another."
        for r in (r1, r2):
            if extra.strip() not in r["caption"]:
                r["caption"] = r["caption"].rstrip() + extra
        with open(a.out + ".csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(r1.keys()))
            w.writeheader()
            w.writerows([r1, r2])
    print(f"[auto] wrote {a.out}_mask.npy / .json / .jpg" + (" / .csv" if a.csv and info["stalled"] else ""))


if __name__ == "__main__":
    main()
