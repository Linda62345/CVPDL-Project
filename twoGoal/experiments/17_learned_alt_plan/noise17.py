"""
17 第 1 步：Goal Force 的方向雜訊（只用追蹤量到的方向，不用使用者的成敗標記；每個場景用 leave-one-scene-out）。
三種雜訊（角度，度；0° = 右、90° = 上）：
  goal  ：目標力加在 A（只有目標力）→ A 實際的方向 − 給的目標力方向（07 B1v2/B1delay、15 g…、16 第 1 段）
  push  ：直接力加在母球（只有直接力）→ 母球實際的方向 − 給的推的方向（07 B2v2/B2naive、09、10 L、15 r…）
  coll  ：直接力的影片裡，撞擊的物理 → A 實際的方向 − 「撞擊時母球 → A 的連心線」（等質量碰撞 A 會沿連心線走）
量法和 16 相同：開始動之後跳過 5 幀、用 10 幀量方向（碰撞當下追蹤會抖）。母球只跳過 1 幀。
只收：輸入是原始照片（檔名的座標和場景的母球、A 一致）、球有真的動（> 8 px）、A 不是提早動（目標力那組）。
輸出 results/noise17.json（每支影片的誤差 + 每個場景 LOSO 的 σ）、results/noise17.md。
"""
import glob, json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "16_stagewise_gf"))
import seg  # noqa: E402

SETS = {"goal": ["07_plan_v2/outputs/B1v2", "07_plan_v2/outputs/B1delay", "15_physics_gf_step30/outputs_goal", "16_stagewise_gf/outputs"],
        "push": ["07_plan_v2/outputs/B2v2", "07_plan_v2/outputs/B2naive", "07_plan_v2/outputs/_run_B2naive", "07_plan_v2/outputs/_run_B2v2",
                 "09_alt_goal/outputs", "10_learned_planner/videos/outputs", "15_physics_gf_step30/outputs"]}
RX = re.compile(r"prj_coords_([\d.]+)_([\d.]+)__tgt_coords_([\d.]+)_([\d.]+)__.*prj_force_([-\d.]+)__prj_angle_([-\d.]+)__tgt_indirect_force_([-\d.]+)__tgt_indirect_angle_([-\d.]+)__")


def videos(kind):
    seen, out = set(), []
    for d in SETS[kind]:
        for v in glob.glob(os.path.join(EXP, d, "**", "*.mp4"), recursive=True):
            b = os.path.basename(v)
            if not re.search(r"__seed_\d+\.mp4$", b) or "_bugrun" in v or "goal2" in b or b in seen: continue
            if "16_stagewise" in v and "_s1_" not in b: continue          # 16 只收第 1 段（輸入是原始照片）
            m = RX.search(b); sc = re.search(r"(pool\d+b?)", b)
            if not m or not sc: continue
            f = list(map(float, m.groups())); S = seg.scene(sc.group(1))
            okC = abs(f[0] * 832 - S["C"][0]) < 15 and abs((1 - f[1]) * 480 - S["C"][1]) < 15
            okA = abs(f[2] * 832 - S["A"][0]) < 15 and abs((1 - f[3]) * 480 - S["A"][1]) < 15
            if not (okC and okA): continue
            if kind == "goal" and not (f[4] < 0 and f[6] > 0): continue
            if kind == "push" and not (f[4] > 0 and f[6] < 0): continue
            seen.add(b); out.append((sc.group(1), v, f[5] if kind == "push" else f[7]))
    return out


def measure_goal(v, S, th):
    tr = seg.track(v, [S["C"], S["A"], S["B"]], S["r"])
    if tr is None: return None
    pc, pa, _ = tr
    e, d, oc, oa = seg.early(pc, pa, S["r"])
    if oa < 0 or e: return None
    h, dist = seg.heading(pa, oa, skip=seg.MEAS_SKIP)
    return None if h is None or dist < 8 else dict(err=round(seg.sdiff(h, th), 1), meas=round(h, 1))


def measure_push(v, S, phi):
    tr = seg.track(v, [S["C"], S["A"], S["B"]], S["r"])
    if tr is None: return None
    pc, pa, _ = tr; r = S["r"]; out = {}
    oc = seg.onset(pc)
    if oc < 0: return None
    h, dist = seg.heading(pc, oc, skip=1, k=6)
    if h is not None and dist >= 8: out["push_err"] = round(seg.sdiff(h, phi), 1)
    oa = seg.onset(pa)
    ic, dmin = seg.contact_frame(pc, pa, r, max(oa, 0) + 3) if oa >= 0 else (-1, None)
    if oa >= 0 and ic >= 0 and oc < oa:
        hA, dA = seg.heading(pa, oa, skip=seg.MEAS_SKIP)
        loc = seg.ang(pa[ic] - pc[ic])
        if hA is not None and dA >= 8: out["coll_err"] = round(seg.sdiff(hA, loc), 1)
    return out or None


def robust_sd(x):
    x = np.asarray(x, float)
    return float(1.4826 * np.median(np.abs(x - np.median(x)))) if len(x) >= 3 else None


def main():
    rows = []
    for sc, v, th in videos("goal"):
        m = measure_goal(v, seg.scene(sc), th)
        if m: rows.append(dict(kind="goal", scene=sc, video=os.path.relpath(v, EXP), given=th, **m))
    for sc, v, phi in videos("push"):
        m = measure_push(v, seg.scene(sc), phi)
        if m:
            if "push_err" in m: rows.append(dict(kind="push", scene=sc, video=os.path.relpath(v, EXP), given=phi, err=m["push_err"]))
            if "coll_err" in m: rows.append(dict(kind="coll", scene=sc, video=os.path.relpath(v, EXP), given=phi, err=m["coll_err"]))
    loso = {}
    for sc in seg.ORDER:
        loso[sc] = {}
        for k in ("goal", "push", "coll"):
            e = [r["err"] for r in rows if r["kind"] == k and r["scene"] != sc]
            loso[sc][k] = dict(n=len(e), bias=round(float(np.median(e)), 1) if e else None, sd=round(robust_sd(e), 1) if robust_sd(e) else None,
                               rms=round(float(np.sqrt(np.mean(np.square(e)))), 1) if e else None)
    allk = {k: [r["err"] for r in rows if r["kind"] == k] for k in ("goal", "push", "coll")}
    json.dump(dict(rows=rows, loso=loso), open(os.path.join(HERE, "results", "noise17.json"), "w"), indent=1)
    L = ["# 17 第 1 步：Goal Force 的方向雜訊（追蹤量到的方向，LOSO）\n", "| 種類 | 影片數 | 中位數偏差 | σ（穩健） | RMS |", "|---|---|---|---|---|"]
    for k, e in allk.items():
        L.append(f"| {k} | {len(e)} | {np.median(e):.1f} | {robust_sd(e):.1f} | {np.sqrt(np.mean(np.square(e))):.1f} |")
    L += ["\n## 每個場景（各自的誤差；LOSO 的 σ = 不含這個場景）\n", "| 場景 | goal 誤差 | push 誤差 | coll 誤差 | LOSO σ goal / push / coll |", "|---|---|---|---|---|"]
    for sc in seg.ORDER:
        f = lambda k: " ".join(f"{r['err']:+.0f}" for r in rows if r["kind"] == k and r["scene"] == sc)
        lo = loso[sc]
        L.append(f"| {sc} | {f('goal')} | {f('push')} | {f('coll')} | {lo['goal']['sd']} / {lo['push']['sd']} / {lo['coll']['sd']} |")
    open(os.path.join(HERE, "results", "noise17.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
