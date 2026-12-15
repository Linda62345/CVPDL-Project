"""從同一份追蹤結果，做出兩個 3D 重播版本（只用 CPU）：

raw（忠實版）：和 build_replay.py 一樣（5 幀平均 + 出畫面外插），完全保留 Goal Force 影片的時間點；
    另外記錄每次「被撞球開始動」的那一刻，撞球和被撞球在 3D 裡實際差多遠（events），輸出時標出假碰撞。
fixed（修正版）：
    1. 先用 5 幀中位數去掉追蹤的單幀抖動；
    2. 每顆球在「開始動」之前固定在起點（去掉偷跑的小滑動）；只對開始動之後的那段做 5 幀平均；
    3. 碰撞對齊：被撞球開始動的那一幀，把撞球移到「被撞球的起點 − 兩球半徑和 × 被撞球的出發方向」
       （也就是物理上正確的接觸位置：被撞球沿著兩球球心連線出發），前 12 幀 / 後 15 幀線性過渡；
    4. 出畫面的球照 ViewForce 的阻力外插（同 build_replay.py）；
    5. 超出桌面的位置對桌邊鏡射（等同碰邊反彈），不會掉出桌外。
輸出 viewer/models/<id>_raw.json、<id>_fixed.json（＋ glb、影片複本），並更新 replays.json。
同時印出修正版投影回原影片後和追蹤點的像素差，確認修正沒有離原影片太遠。
"""
import json, os, shutil
import cv2
import numpy as np

import build_replay as b

HERE = b.HERE; MODELS = os.path.join(HERE, "viewer/models"); VIDS = os.path.join(HERE, "viewer/videos")


def median5(p):
    pad = np.pad(p, ((2, 2), (0, 0)), mode="edge")
    return np.stack([np.median(pad[i:i + 5], 0) for i in range(len(p))])


def onset(p, r, th=0.4, hold=3):
    """離起點超過 th 個半徑、而且之後 hold 幀都維持的第一幀；沒動就回傳 None。"""
    m = np.linalg.norm((p - p[0])[:, [0, 2]], axis=1) > th * r
    for i in range(1, len(p) - hold):
        if m[i:i + hold + 1].all(): return i
    return None


def taper(n, a, s, z):
    """權重：a→s 從 0 升到 1，s→z 從 1 降到 0。"""
    w = np.zeros(n)
    for t in range(max(a, 0), min(z, n - 1) + 1):
        w[t] = (t - a) / max(s - a, 1) if t <= s else 1 - (t - s) / max(z - s, 1)
    return np.clip(w, 0, 1)


def fold(p, center, span, r):
    """超出桌面就對桌邊鏡射（多次反彈也處理）。"""
    p = p.copy()
    for a, half in ((0, span[0] / 2 - r), (2, span[1] / 2 - r)):
        lo, hi = center[a] - half, center[a] + half
        for _ in range(4):
            p[:, a] = np.where(p[:, a] < lo, 2 * lo - p[:, a], p[:, a])
            p[:, a] = np.where(p[:, a] > hi, 2 * hi - p[:, a], p[:, a])
    return p


def separate(P, Rk, P_all, R_all, idx, starts, iters=6):
    """逐幀把重疊的球推開：會動的球讓開，還沒開始動的球（和其他不動的球）不動。"""
    P = [p.copy() for p in P]; n = len(P[0])
    others = [i for i in range(len(P_all)) if i not in idx]
    for t in range(n):
        mov = [starts[k] is not None and t >= starts[k] for k in range(3)]
        for _ in range(iters):
            for i in range(3):
                for j in range(i + 1, 3):
                    d = (P[i][t] - P[j][t])[[0, 2]]; L = np.linalg.norm(d); need = Rk[i] + Rk[j]
                    if L >= need or L < 1e-9: continue
                    u = d / L; push = need - L
                    wi, wj = (0.5, 0.5) if mov[i] and mov[j] else ((1.0, 0.0) if mov[i] else ((0.0, 1.0) if mov[j] else (0.5, 0.5)))
                    P[i][t][[0, 2]] += wi * push * u; P[j][t][[0, 2]] -= wj * push * u
                for o in others:
                    d = (P[i][t] - P_all[o])[[0, 2]]; L = np.linalg.norm(d); need = Rk[i] + R_all[o]
                    if L < need and L > 1e-9: P[i][t][[0, 2]] += (need - L) * d / L
    return P


def to_video_px(cam, P, box, scale):
    K = np.array(cam["K"]); R = np.array(cam["R"]); Pc = (P - np.array(cam["eye"])) @ R.T
    uv = Pc[:, :2] / Pc[:, 2:3] * [K[0][0], K[1][1]] + [K[0][2], K[1][2]]
    return (uv - [box[0], box[1]]) * scale


def find_events(base, R, tr_px, starts):
    """被撞球（A、B）開始動的那一幀，和當時最可能的撞球（原影片裡最靠近的那顆）。"""
    ev = []
    for x in (1, 2):
        s = starts[x]
        if s is None: continue
        cands = [h for h in range(3) if h != x and starts[h] is not None and starts[h] < s]
        if not cands: continue
        lo = max(0, s - 8); hi = min(len(base[x]), s + 4)
        h = min(cands, key=lambda h: np.linalg.norm(tr_px[h][lo:hi] - tr_px[x][lo:hi], axis=1).min())
        ev.append(dict(h=h, x=x, s=s))
    return sorted(ev, key=lambda e: e["s"])


def main():
    replays = [r for r in json.load(open(os.path.join(MODELS, "replays.json"))) if not r["id"].endswith(("_raw", "_fixed"))]
    plans = {p["scene"]: p for p in json.load(open(os.path.join(b.EXP, "07_plan_v2/plans.json")))}
    report = []
    for tid, sc in b.VIDEOS:
        video = b.video_of(tid, sc); s = b.SUMM[sc]; box = s["crop_box"]; scale = 832.0 / (box[2] - box[0])
        cam = b.CAM[sc]; vfs = json.load(open(os.path.join(b.VF, f"{cam['vf_scene']}.json")))
        r_vid = float(plans[sc]["r_px"])
        tr = b.track_multi(video, [np.array(s[k], float) for k in ("C", "A", "B")], r_vid)
        tr = [np.asarray(t, float) for t in tr]; n = min(len(t) for t in tr); tr = [t[:n] for t in tr]
        vc = cv2.VideoCapture(video); fps = vc.get(cv2.CAP_PROP_FPS) or 16.0; w = int(vc.get(3)); h = int(vc.get(4))
        P_all = np.array(vfs["tracks"][0], float); R_all = np.array(vfs["radii"], float)
        idx = cam["C_A_B_index"]; P_all[idx] = np.array(cam["CAB_world"]); Rk = [R_all[i] for i in idx]
        center, span = vfs["center"], vfs["span"]
        raw = [b.to_table(cam, tr[k] / scale + [box[0], box[1]], Rk[k]) for k in range(3)]
        exits = [b.exit_frame(tr[k], w, h, r_vid) for k in range(3)]

        # ---- raw（忠實版）：和 build_replay.py 相同 ----
        P_raw = []
        for k in range(3):
            wk = b.smooth(raw[k])
            if exits[k] is not None: wk = b.extrapolate(wk, raw[k], exits[k], fps, Rk[k], center, span)
            P_raw.append(wk)

        # ---- 事件：被撞球什麼時候開始動、被誰撞 ----
        base = [median5(raw[k]) for k in range(3)]
        starts = [onset(base[k], Rk[k]) for k in range(3)]
        events = find_events(base, Rk, tr, starts)
        for e in events:
            hh, x, t0 = e["h"], e["x"], e["s"]; sumR = Rk[hh] + Rk[x]
            gap = (np.linalg.norm((P_raw[hh][t0] - P_raw[x][t0])[[0, 2]]) - sumR) / Rk[x]
            mind = np.linalg.norm((P_raw[hh][:t0 + 1] - P_raw[x][:t0 + 1])[:, [0, 2]], axis=1)
            e.update(hitter="CAB"[hh], target="CAB"[x], gap_r=round(float(gap), 2),
                     min_gap_before_r=round(float((mind.min() - sumR) / Rk[x]), 2),
                     fake=bool(gap > 0.5))

        # ---- fixed（修正版）----
        P = []
        for k in range(3):
            p = base[k].copy(); st = starts[k]
            if st is None: p[:] = p[0]
            else:
                p[:st] = p[0]
                seg = b.smooth(p[st - 1:])                                   # 只平滑開始動之後那段
                p[st:] = seg[1:]
            P.append(p)
        for e in events:
            hh, x, t0 = e["h"], e["x"], e["s"]; sumR = Rk[hh] + Rk[x]
            X0 = P[x][0].copy()
            j = min(t0 + 4, n - 1); d = (P[x][j] - X0)[[0, 2]]
            if np.linalg.norm(d) < 0.3 * Rk[x]: d = (X0 - P[hh][t0])[[0, 2]]
            d = d / (np.linalg.norm(d) + 1e-9); base_ang = np.arctan2(d[1], d[0])
            # 接觸法線（撞球→被撞球）可以和被撞球的出發方向差 ±60°：取讓撞球移動最少的那個
            best = None
            for da in np.radians(np.linspace(-60, 60, 121)):
                nrm = np.array([np.cos(base_ang + da), np.sin(base_ang + da)])
                cand = X0[[0, 2]] - sumR * nrm; c = np.linalg.norm(cand - P[hh][t0][[0, 2]])
                if best is None or c < best[0]: best = (c, cand)
            target = P[hh][t0].copy(); target[[0, 2]] = best[1]
            a = max((starts[hh] or 0), t0 - 12)
            wgt = taper(n, a, t0, t0 + 15)
            P[hh] = P[hh] + wgt[:, None] * (target - P[hh][t0])[None]
            # 被撞球在開始動那一刻剛好在起點，之後 6 幀內接回追蹤
            off = X0 - P[x][t0]; wx = taper(n, t0, t0, t0 + 6)
            P[x] = P[x] + wx[:, None] * off[None]
            e["fixed_shift_r"] = round(float(np.linalg.norm((target - P_raw[hh][t0])[[0, 2]]) / Rk[hh]), 2)
        for k in range(3):
            if exits[k] is not None: P[k] = b.extrapolate(P[k], P[k], exits[k], fps, Rk[k], center, span)
            P[k] = fold(P[k], center, span, Rk[k])
        P = separate(P, Rk, P_all, R_all, idx, starts)
        for k in range(3): P[k] = fold(P[k], center, span, Rk[k])

        # ---- 檢查 ----
        chk = dict(id=tid, events=events)
        for name, Q in (("raw", P_raw), ("fixed", P)):
            off_tab = []
            for k in range(3):
                q = Q[k]; o = np.maximum(np.abs(q[:, 0] - center[0]) - (span[0] / 2 - Rk[k]),
                                         np.abs(q[:, 2] - center[2]) - (span[1] / 2 - Rk[k]))
                off_tab.append(round(float(max(o.max(), 0) / Rk[k]), 1))
            pen = []
            for i, j in ((0, 1), (0, 2), (1, 2)):
                dd = np.linalg.norm((Q[i] - Q[j])[:, [0, 2]], axis=1) - (Rk[i] + Rk[j])
                pen.append(round(float(min(dd.min(), 0) / Rk[i]), 2))
            chk[name] = dict(off_table_r=off_tab, overlap_r=pen)
        last = [exits[k] if exits[k] is not None else n for k in range(3)]
        chk["fixed_px_dev_max"] = [round(float(np.linalg.norm(to_video_px(cam, P[k][:last[k]], box, scale) - tr[k][:last[k]], axis=1).max()), 1) for k in range(3)]
        chk["fixed_px_dev_median"] = [round(float(np.median(np.linalg.norm(to_video_px(cam, P[k][:last[k]], box, scale) - tr[k][:last[k]], axis=1))), 1) for k in range(3)]
        report.append(chk); print(json.dumps(chk, ensure_ascii=False), flush=True)

        # ---- 輸出 ----
        src = json.load(open(os.path.join(MODELS, f"{tid}.json")))
        for ver, Q, lab in (("raw", P_raw, "RAW: Goal Force motion as is"), ("fixed", P, "FIXED: contact-aligned, kept on table")):
            frames = []
            for i in range(n):
                pos = P_all.copy()
                for k in range(3): pos[idx[k]] = Q[k][i]
                frames.append(np.round(pos, 5).tolist())
            out = dict(src); out.update(scene=f"{tid}_{ver}", tracks=frames, version=ver, version_label=lab, events=events)
            vid = f"{tid}_{ver}"
            json.dump(out, open(os.path.join(MODELS, f"{vid}.json"), "w"))
            shutil.copy(os.path.join(MODELS, f"{tid}.glb"), os.path.join(MODELS, f"{vid}.glb"))
            shutil.copy(os.path.join(VIDS, f"{tid}.mp4"), os.path.join(VIDS, f"{vid}.mp4"))
            replays.append(dict(id=vid, scene=sc, frames=n, fps=fps))
    json.dump(replays, open(os.path.join(MODELS, "replays.json"), "w"), indent=1)
    json.dump(report, open(os.path.join(HERE, "versions_check.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
