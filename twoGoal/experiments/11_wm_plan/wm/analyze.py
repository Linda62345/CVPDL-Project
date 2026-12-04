"""
11：從追蹤軌跡量「Goal Force 的物理」，和 07 的模擬器假設比較。
每支直接力影片量：
  母球：實際出發方向（和指令角度比）、初速（px/幀）
  碰 A：碰撞那幀的連心線方向（物理上 A 該走的方向） vs A 實際方向；A 的初速 / 母球碰前速度（速度傳遞比）
  母球碰後：實際偏出方向 vs 物理的 90° 規則
  A 撞完之後滾多遠、減速度
輸出：data/physics.json、印出統計
"""
import json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(os.path.dirname(HERE))
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
ang = lambda d: float(np.degrees(np.arctan2(-d[1], d[0])) % 360)   # 影像座標 → y 向上的角度
ad = lambda a, b: abs((a - b + 180) % 360 - 180)
sd = lambda a, b: (a - b + 180) % 360 - 180


def onset(p, thr=1.2, k=3):
    s = np.linalg.norm(np.diff(p, axis=0), axis=1)
    for i in range(len(s) - k):
        if (s[i:i + k] > thr).all():
            return i
    return -1


def speed(p, i, k=4):
    j = min(i + k, len(p) - 1)
    return float(np.linalg.norm(p[j] - p[i]) / max(j - i, 1))


def main():
    meta = json.load(open(os.path.join(HERE, "data", "meta.json"))); T = np.load(os.path.join(HERE, "data", "tracks.npz"))
    out = []
    for m in meta:
        t = T[m["key"]]; C, A, B = t[:, 0], t[:, 1], t[:, 2]; r = PLANS[m["scene"]]["r_px"]
        oc, oa, ob = onset(C), onset(A), onset(B)
        d = dict(m)
        if oc < 0:
            d["cue_moved"] = False; out.append(d); continue
        d["cue_moved"] = True
        j = min(oc + 6, len(C) - 1)
        d["cue_dir"] = ang(C[j] - C[oc]); d["cue_dir_err"] = sd(d["cue_dir"], m["push_angle"]); d["cue_v0"] = speed(C, oc, 4)
        dist = np.linalg.norm(C - A, axis=1); ic = int(np.argmin(dist[: (ob if ob > 0 else len(C))])) if len(C) else -1
        d["A_contact"] = bool(dist[ic] < 2.6 * r); d["contact_frame"] = ic
        if d["A_contact"] and oa >= 0:
            loc = ang(A[ic] - C[ic])                      # 連心線方向（母球 → A）
            ja = min(oa + 10, len(A) - 1)
            d["A_dir_phys"] = loc; d["A_dir_video"] = ang(A[ja] - A[oa]); d["A_dir_err"] = sd(d["A_dir_video"], loc)
            vin = speed(C, max(ic - 4, 0), 4); vA = speed(A, oa, 4)
            d["v_cue_in"] = vin; d["v_A_out"] = vA; d["transfer"] = vA / max(vin, 1e-3)
            d["A_travel"] = float(np.sum(np.linalg.norm(np.diff(A[oa:], axis=0), axis=1)))
            jc = min(ic + 10, len(C) - 1); post = C[jc] - C[ic]
            if np.linalg.norm(post) > 5:
                d["cue_post_dir"] = ang(post)
                cut = sd(d["cue_dir"], loc)                # 切球角：母球方向和連心線的夾角
                d["cut"] = cut
                d["cue_post_phys"] = (loc + (90 if cut > 0 else -90)) % 360 if abs(cut) > 3 else None
                if d["cue_post_phys"] is not None:
                    d["cue_post_err"] = sd(d["cue_post_dir"], d["cue_post_phys"])
        d["B_moved"] = bool(ob >= 0 and np.linalg.norm(B[-1] - B[ob]) > 10)
        out.append(d)
    json.dump(out, open(os.path.join(HERE, "data", "physics.json"), "w"), indent=1)
    g = lambda k: np.array([o[k] for o in out if o.get(k) is not None], float)
    print("videos", len(out), "cue moved", sum(o["cue_moved"] for o in out), "A contact", sum(o.get("A_contact", False) for o in out))
    for k in ("cue_dir_err", "A_dir_err", "cue_post_err", "transfer", "cue_v0", "v_cue_in", "v_A_out", "A_travel"):
        v = g(k)
        if len(v):
            print(f"{k:14s} n={len(v):2d} median={np.median(v):7.2f} mean|.|={np.mean(np.abs(v)):7.2f} p25={np.percentile(v,25):7.2f} p75={np.percentile(v,75):7.2f}")


if __name__ == "__main__":
    main()
