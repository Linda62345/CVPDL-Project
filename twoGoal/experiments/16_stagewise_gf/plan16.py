"""
16 第 0 步：用 07 的模擬器（同一個 Sim、同一個減速度、同一組推法網格）窮舉母球推法，排出第 1 段的候選。
- 接力：A 被母球先撞，A 再撞 B，B 被撞之前**不碰邊**；
- 開侖：A 被母球先撞，母球再撞 B，**不碰邊**；
- bank（pool3）：A 被母球先撞，A 碰邊之後撞 B（使用者 12/10：桌邊在哪讓 Goal Force 自己判斷；這裡的畫面邊框只用來排序）。
分數 = A 方向誤差 + B 方向誤差（順序做得到的推法裡最小）。找不到時放寬影片長度限制。
候選 = 依分數排序、A 的方向（θA'）彼此相差 ≥ 6° 的前 6 個。第 1 段用第 1 個；重新規劃時往下取。
輸出 results/plans16.json。用法：python plan16.py
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(EXP, "07_plan_v2"))
import make_plan_v2_inputs as P7  # noqa: E402  07 的模擬器設定
import seg  # noqa: E402

OUT = os.path.join(HERE, "results", "plans16.json")


def candidates(sc, n=6, sep=6.0):
    S = seg.scene(sc); r_px = S["r"]; m_per_px = P7.R / r_px
    to_m = lambda p: np.array([p[0], P7.H - p[1]], float) * m_per_px
    pos = np.stack([to_m(S["C"]), to_m(S["A"]), to_m(S["B"])])
    dec = P7.DECEL_PX * m_per_px
    sim = P7.Sim(table=(P7.W * m_per_px, P7.H * m_per_px), r=P7.R, decel=dec, t_max=P7.VIDEO_SEC + 1)
    sp = np.sqrt(2 * dec * P7.D_GRID * m_per_px)
    Aa, Ss = np.meshgrid(P7.ANGS, sp, indexing="ij"); a, v = Aa.ravel(), Ss.ravel()
    res = sim.run(pos, 0, a, v)
    JA, JB = res["first_J"][:, 1], res["first_J"][:, 2]
    hit = lambda J: np.linalg.norm(J, axis=-1) >= P7.J_MIN
    dA = P7.ang(JA[:, 0], JA[:, 1]); dB = P7.ang(JB[:, 0], JB[:, 1])
    eA = np.where(hit(JA), P7.adiff(dA, S["thA"]), 180.0); eB = np.where(hit(JB), P7.adiff(dB, S["thB"]), 180.0)
    tA, tB = res["first_t"][:, 1], res["first_t"][:, 2]
    by1, by2, c2 = res["first_by"][:, 1], res["first_by"][:, 2], res["first_cush"][:, 2]
    base = (by1 == 0) & (tA <= tB) & hit(JA) & hit(JB)
    kind = S["kind"]
    # 不碰邊用幾何判斷（07 的 first_cush 會把母球撞完 A 之後碰到畫面邊框也算進去）：
    #   接力：A 從原位沿 θA' 的直線會碰到 B；開侖：母球撞 A 之後（切線方向）從撞擊點的直線會碰到 B，且 A 的直線不會先碰到 B
    base1 = (by1 == 0) & hit(JA); geo = np.zeros(len(a), bool); dBg = np.full(len(a), np.nan)
    for i in np.where(base1)[0]:
        nv = seg.uvec(dA[i]); u = seg.uvec(a[i]); Pc = S["A"] - 2 * S["r"] * nv
        if kind == "chain":
            h = seg.ray_hit(S["A"], dA[i], S["B"], S["r"])
        elif kind == "carom":
            t = u - (u @ nv) * nv
            h = None if (np.linalg.norm(t) < 1e-3 or seg.ray_hit(S["A"], dA[i], S["B"], S["r"])) else seg.ray_hit(Pc, seg.ang(t), S["B"], S["r"])
        else:
            h = None
        if h: geo[i] = True; dBg[i] = h["thB"]
    if kind == "bank": ok = base & (by2 == 1) & (c2 >= 1)
    else:
        ok = base1 & geo; dB = np.where(geo, dBg, dB); eB = np.where(geo, P7.adiff(dB, S["thB"]), 180.0)
    relaxed = False
    if kind == "bank":
        inT = ok & (tB <= P7.VIDEO_SEC)
        if inT.any(): ok = inT
        else: relaxed = True
    if not ok.any():
        return dict(scene=sc, kind=kind, feasible_order=False, cands=[])
    score = np.where(ok, eA + eB, np.inf); idx = np.argsort(score)
    out = []
    for i in idx:
        if not np.isfinite(score[i]) or len(out) >= n: break
        if any(abs(seg.sdiff(dA[i], c["thA"])) < sep for c in out): continue
        out.append(dict(thA=round(float(dA[i]), 1), thB=round(float(dB[i]), 1), errA=round(float(eA[i]), 1), errB=round(float(eB[i]), 1),
                        push=float(a[i]), tA_frame=int(min(round(float(tA[i]) * P7.FPS), 70)),
                        cue_speed_px=round(float(v[i] / m_per_px / P7.FPS), 2)))
    return dict(scene=sc, kind=kind, feasible_order=True, time_relaxed=relaxed, goal_A=S["thA"], goal_B=S["thB"], cands=out)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    plans = {sc: candidates(sc) for sc in seg.ORDER}
    json.dump(plans, open(OUT, "w"), indent=1)
    for sc, p in plans.items():
        c = p["cands"][:3]
        print(sc, p["kind"], "relaxed" if p.get("time_relaxed") else "", [(x["thA"], x["errA"], x["errB"], x["tA_frame"]) for x in c])


if __name__ == "__main__":
    main()
