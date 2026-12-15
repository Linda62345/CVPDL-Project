"""
驗收迴圈的自動驗證器（research_plan_v5 E1、E2）。

輸入一支生成影片 + 場景（母球 C、A、B 在第 0 幀的位置，A、B 的目標方向），輸出：
- 每顆球開始移動的幀（onset）、移動方向
- 判斷：cue_first（母球最先動）、A_hit_by_cue（A 開始動時母球就在旁邊）、A_dir_ok、B_moved、B_dir_ok、order_ok（A 比 B 先動）
- both_ok = A_hit_by_cue & A_dir_ok & B_moved & B_dir_ok & order_ok（和人工評分的「雙目標成功」同一個定義）
- score：用來在多支候選影片裡排序（滿足的條件數，再扣掉方向誤差）

追蹤：三顆球各自做模板比對（同 06 的 analyze_calib.track），另外加一條限制：
一顆球的追蹤框不能跳到另一顆球目前的位置上（碰撞時最容易追錯）。
方向的判定門檻和人工評分一致：45°。
"""
import json, os
import cv2
import numpy as np

FPS = 15
ANG_OK = 45.0


def adiff(a, b):
    return abs((a - b + 180) % 360 - 180)


def track_multi(video, starts, r, search=40, min_score=0.45):
    vc = cv2.VideoCapture(video)
    ok, f = vc.read()
    if not ok:
        return None
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
    rr = int(max(6, min(r, 20)))
    pos = [list(map(float, p)) for p in starts]
    tpls = [g[int(y) - rr:int(y) + rr + 1, int(x) - rr:int(x) + rr + 1].copy() for x, y in pos]
    traj = [[tuple(p)] for p in pos]
    while True:
        ok, f = vc.read()
        if not ok:
            break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
        new_pos = []
        for k, (x, y) in enumerate(pos):
            xa, ya = int(max(x - search - rr, 0)), int(max(y - search - rr, 0))
            xb, yb = int(min(x + search + rr + 1, g.shape[1])), int(min(y + search + rr + 1, g.shape[0]))
            win = g[ya:yb, xa:xb]
            tpl = tpls[k]
            if tpl.shape[0] < 3 or win.shape[0] <= tpl.shape[0] or win.shape[1] <= tpl.shape[1]:
                new_pos.append((x, y)); continue
            m = cv2.matchTemplate(win, tpl, cv2.TM_CCOEFF_NORMED)
            # 其他球目前的位置附近不准選（避免追到別顆球）
            for j, (ox, oy) in enumerate(pos):
                if j == k:
                    continue
                cx, cy = int(ox - xa - rr), int(oy - ya - rr)
                y0, y1 = max(cy - rr, 0), min(cy + rr + 1, m.shape[0]); x0, x1 = max(cx - rr, 0), min(cx + rr + 1, m.shape[1])
                if y0 < y1 and x0 < x1:
                    m[y0:y1, x0:x1] = -1
            _, sc, _, loc = cv2.minMaxLoc(m)
            if sc >= min_score:
                nx, ny = xa + loc[0] + rr, ya + loc[1] + rr
                patch = g[int(ny) - rr:int(ny) + rr + 1, int(nx) - rr:int(nx) + rr + 1]
                if patch.shape == tpl.shape:
                    tpls[k] = 0.85 * tpl + 0.15 * patch
                new_pos.append((nx, ny))
            else:
                new_pos.append((x, y))
        pos = [list(p) for p in new_pos]
        for k in range(len(pos)):
            traj[k].append(tuple(pos[k]))
    return [np.array(t) for t in traj]


def onset(p, thr_px=1.2, sustain=3):
    """球開始移動的幀：平滑後的每幀位移連續 sustain 幀超過 thr_px。"""
    step = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.convolve(step, np.ones(3) / 3, mode="same")
    mv = s > thr_px
    for i in range(len(mv) - sustain):
        if mv[i:i + sustain].all():
            return i
    return -1


def direction(p, i0, k=12):
    """從開始移動那幀起 k 幀的位移方向（影像座標 → 0°=右、90°=上）。"""
    if i0 < 0:
        return None, 0.0
    j = min(i0 + k, len(p) - 1)
    d = p[j] - p[i0]
    return float(np.degrees(np.arctan2(-d[1], d[0])) % 360), float(np.linalg.norm(p[-1] - p[i0]))


def judge(video, C, A, B, thA, thB, r):
    tr = track_multi(video, [C, A, B], r)
    if tr is None:
        return None
    return judge_tracks(tr, thA, thB, r)


def judge_tracks(tr, thA, thB, r):
    """judge() 的後半：已經有三顆球的軌跡（track_multi 的輸出）時直接判斷，不用再追蹤一次（12 用）。"""
    pc, pa, pb = tr
    oc, oa, ob = onset(pc), onset(pa), onset(pb)
    dA, distA = direction(pa, oa)
    dB, distB = direction(pb, ob)
    near = lambda i, p, q: i >= 0 and np.linalg.norm(p[i] - q[i]) < 3.5 * r
    res = dict(
        onset_C=oc, onset_A=oa, onset_B=ob,
        dirA=None if dA is None else round(dA, 1), dirB=None if dB is None else round(dB, 1),
        distA=round(distA, 1), distB=round(distB, 1),
        cue_first=bool(oc >= 0 and (oa < 0 or oc <= oa) and (ob < 0 or oc <= ob)),
        A_hit_by_cue=bool(oa >= 0 and (near(oa, pc, pa) or near(min(oa + 2, len(pa) - 1), pc, pa))),
        A_dir_ok=bool(dA is not None and distA > 10 and adiff(dA, thA) <= ANG_OK),
        B_moved=bool(ob >= 0 and distB > 10),
        B_dir_ok=bool(dB is not None and distB > 10 and adiff(dB, thB) <= ANG_OK),
        order_ok=bool(oa >= 0 and ob >= 0 and oa <= ob),
    )
    res["both_ok"] = bool(res["A_hit_by_cue"] and res["A_dir_ok"] and res["B_moved"] and res["B_dir_ok"] and res["order_ok"])
    # 使用者的成功定義（2026-12-04）：「順序對、兩顆球都有撞到、看起來合理」，不要求方向。
    #   A_contact：B 開始動之前，母球曾經碰到 A（球心距離 < 2.6r；A 不一定有動，例如 02/03 pool8 紅球幾乎沒動）
    #   B_hit    ：B 開始動的那幾幀，母球或 A 在 B 旁邊（B 是被撞的，不是自己動）
    #   seq_ok   = 母球最先動 & A_contact & B 有動 & B_hit & A 的接觸發生在 B 開始動之前
    end = ob if ob >= 0 else len(pc)
    dCA = np.linalg.norm(pc[:end + 1] - pa[:end + 1], axis=1)
    i_contact = int(np.argmin(dCA)) if len(dCA) else -1
    res["A_contact"] = bool(len(dCA) and dCA.min() < 2.6 * r)
    res["A_contact_frame"] = i_contact if res["A_contact"] else -1
    hitB = lambda q: any(np.linalg.norm(q[k] - pb[k]) < 3.5 * r for k in range(max(ob - 2, 0), min(ob + 3, len(pb))))
    res["B_hit"] = bool(ob >= 0 and (hitB(pc) or hitB(pa)))
    res["seq_ok"] = bool(res["cue_first"] and res["A_contact"] and res["B_moved"] and res["B_hit"] and res["A_contact_frame"] <= ob)
    errA = adiff(dA, thA) if dA is not None else 180
    errB = adiff(dB, thB) if dB is not None else 180
    res["score"] = round(sum(res[k] for k in ("cue_first", "A_hit_by_cue", "A_dir_ok", "B_moved", "B_dir_ok", "order_ok"))
                         + 3 * res["both_ok"] - (errA + errB) / 180, 3)
    res["traj"] = {k: v[::5].round(1).tolist() for k, v in zip("CAB", (pc, pa, pb))}
    return res
