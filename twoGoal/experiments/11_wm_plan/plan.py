"""
11：用 GF-WM（Goal Force 校正版 world model）規劃，產生影片的輸入 CSV。規劃完全不用 Goal Force，只用 wm/gfwm.py。

動作 = 推的方向 φ（每 1°）。caption 的打法照你的設計（pool1–4 開侖、pool5–8 接力）；
配對時依新的 B 方向決定：B 的方向在「A → B」45° 內就寫接力，否則寫開侖。
（一開始讓規劃器自己選打法，它幾乎都選開侖：GF-WM 讓開侖 caption 多一條「母球轉向 B」的路，這是模型的偏差，所以改成固定。）
caption 直接寫「你的目標方向」（A、B 的方向詞），不再寫模擬器的結果（07、10 的 caption 是模擬結果）。
目標：最大化 p_full（順序對、而且 A、B 方向都在 45° 內 = 原始計劃書的雙目標成功），同分看 p_seq（你的定義）。

每個場景產生：
  main：你原本的兩支箭頭（θA、θB）
  pair：配對，A 的箭頭不變，B 換一個方向 θB'（8 個方向詞裡，和 θB 至少差 90°、GF-WM 預測最做得到的那個）
對照（不用新影片）：07 B2v2（舊模擬器規劃）、07 B2naive（直接瞄準 A）、10 學習式規劃器，在 GF-WM 下預測的 p_full / p_seq。
輸出：data/<場景>_main.csv、data/<場景>_pair.csv、data/images/、plans.json、plans.md
用法：goal-force/venv/bin/python twoGoal/experiments/11_wm_plan/plan.py
"""
import csv, json, os, shutil, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "wm")); sys.path.insert(0, os.path.join(EXP, "01_baseline")); sys.path.insert(0, os.path.join(EXP, "05_plan_to_video"))
from gfwm import predict, parse_caption, sd  # noqa: E402
import make_inputs as mi  # noqa: E402
from make_plan_inputs import caption_from_sim  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
NAMES = ["pool1", "pool2", "pool3", "pool4", "pool5", "pool6b", "pool7", "pool8"]
SRC = os.path.join(EXP, "10_learned_planner", "videos", "data")      # 圖片和 CSV 格式沿用 10
yup = lambda p: (p[0], 480 - p[1])
wc = lambda t: float(int(((t + 22.5) % 360) // 45) * 45)            # 方向詞的中心角度


def best_action(C, A, B, r, thA, thB, kind, n=300):
    best = None
    for kind in (kind,):
        for phi in range(360):
            w = predict(C, A, B, r, phi, thA, thB, wc(thA), wc(thB), kind, n=n, seed=phi)
            key = (w["p_full"], w["p_seq"])
            if best is None or key > best[0]:
                best = (key, phi, kind, w)
    (pf, ps), phi, kind, w = best
    w = predict(C, A, B, r, phi, thA, thB, wc(thA), wc(thB), kind, n=2000, seed=12345)   # 用更多樣本重估
    return dict(phi=float(phi), kind=kind, p_full=w["p_full"], p_seq=w["p_seq"], p_hitA=w["p_hitA"], mean_dirA=w["mean_dirA"], mean_dirB=w["mean_dirB"])


def baseline(sc, C, A, B, r, thA, thB, rel):
    import glob
    out = {}
    for tag, pat in (("07 B2v2", f"07_plan_v2/outputs/{sc}/B2v2/*seed_0.mp4"), ("07 B2naive", f"07_plan_v2/outputs/{sc}/B2naive/*seed_0.mp4"),
                     ("10 L0", f"10_learned_planner/videos/outputs/{sc}/L/*seed_0.mp4"), ):
        fs = sorted(f for f in glob.glob(os.path.join(EXP, pat)) if not any(k in f for k in ("with-prompt", "control", "preview")))
        for f in fs[:2] if tag == "10 L0" else fs[:1]:
            phi = float(f.split("prj_angle_")[1].split("__")[0])
            capA, capB, kind = parse_caption(f[:-4] + "-text.json")
            w = predict(C, A, B, r, phi, thA, thB, capA, capB, kind, n=2000, seed=12345)
            out[f"{tag if tag != '10 L0' else '10 L'} {phi:g}°"] = dict(phi=phi, p_full=w["p_full"], p_seq=w["p_seq"], final=rel.get(os.path.relpath(f, EXP)))
    return out


def write_csv(sc, tag, phi, cap):
    row = next(csv.DictReader(open(os.path.join(SRC, f"{sc}_L0.csv"))))
    row["projectile_force_angle"] = f"{phi:.1f}"; row["caption"] = cap
    with open(os.path.join(HERE, "data", f"{sc}_{tag}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys())); w.writeheader(); w.writerow(row)
    return row["projectile_force_magnitude"]


def main():
    os.makedirs(os.path.join(HERE, "data", "images"), exist_ok=True)
    rel = {r["file"]: r["final"] for r in json.load(open(os.path.join(EXP, "08_verify_loop", "results", "rescore_all.json")))}
    res = []
    for sc in NAMES:
        shutil.copy(os.path.join(SRC, "images", f"{sc}.png"), os.path.join(HERE, "data", "images", f"{sc}.png"))
        s = SUMM[f"{sc}_arrowA_goal"]; p = PLANS[sc]; r = p["r_px"]; C, A, B = yup(s["C"]), yup(s["A"]), yup(s["B"])
        scdef = next(x for x in mi.SCENES if x["name"] == sc)
        thA, thB = p["goal_A"], p["goal_B"]
        ukind = "carom" if sc in ("pool1", "pool2", "pool3", "pool4") else "chain"
        ab = float(np.degrees(np.arctan2(B[1] - A[1], B[0] - A[0])) % 360)
        pk = lambda tb: "chain" if abs(sd(tb, ab)) <= 45 else "carom"
        m = best_action(C, A, B, r, thA, thB, ukind)
        m["caption"] = caption_from_sim(scdef, m["kind"], thA, thB)
        m["force"] = write_csv(sc, "main", m["phi"], m["caption"])
        # 配對：A 不變，B 換方向
        cands = []
        for k in range(8):
            tb = k * 45.0
            if abs(sd(tb, wc(thB))) < 90:
                continue
            q = best_action(C, A, B, r, thA, tb, pk(tb), n=150)
            cands.append((q["p_full"], q["p_seq"], tb, q))
        cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
        _, _, tb, q = cands[0]
        q = best_action(C, A, B, r, thA, tb, pk(tb))
        q["thB"] = tb; q["caption"] = caption_from_sim(scdef, q["kind"], thA, tb)
        q["force"] = write_csv(sc, "pair", q["phi"], q["caption"])
        q["push_diff"] = abs(sd(q["phi"], m["phi"]))
        res.append(dict(scene=sc, goal_A=thA, goal_B=thB, main=m, pair=q, baselines=baseline(sc, C, A, B, r, thA, thB, rel)))
        print(sc, "main", m["phi"], m["kind"], round(m["p_full"], 2), round(m["p_seq"], 2), "| pair B'", tb, q["phi"], q["kind"], round(q["p_full"], 2), "push diff", q["push_diff"], flush=True)
    json.dump(res, open(os.path.join(HERE, "plans.json"), "w"), indent=1)
    L = ["# 11 GF-WM 的規劃結果（`plan.py`）", "",
         "p_full = 順序對而且 A、B 方向都在 45° 內（原始的雙目標成功）；p_seq = 順序對（你的定義）。都是 GF-WM 的預測機率。", "",
         "## 你原本的箭頭（main）", "", "| 場景 | 目標 A / B | 推的角度 | caption 打法 | p_full | p_seq | 對照：07 B2v2 / 07 B2naive / 10 L 的預測 p_full（影片實際成敗） |", "|---|---|---|---|---|---|---|"]
    for x in res:
        m = x["main"]; b = "；".join(f"{k}: {v['p_full']:.2f}（{'✓' if v['final'] else '✗' if v['final'] is not None else '?'}）" for k, v in x["baselines"].items())
        L.append(f"| {x['scene']} | {x['goal_A']:.0f}° / {x['goal_B']:.0f}° | {m['phi']:.0f}° | {m['kind']} | {m['p_full']:.2f} | {m['p_seq']:.2f} | {b} |")
    L += ["", "## 配對（A 不變，只換 B 的箭頭）", "", "| 場景 | B 原本 → 換成 | 推的角度（main → pair） | 推法差 | 打法（main → pair） | pair 的 p_full | p_seq |", "|---|---|---|---|---|---|---|"]
    for x in res:
        m, q = x["main"], x["pair"]
        L.append(f"| {x['scene']} | {x['goal_B']:.0f}° → {q['thB']:.0f}° | {m['phi']:.0f}° → {q['phi']:.0f}° | {q['push_diff']:.0f}° | {m['kind']} → {q['kind']} | {q['p_full']:.2f} | {q['p_seq']:.2f} |")
    L += ["", "## caption（main）", ""] + [f"- {x['scene']}：{x['main']['caption']}" for x in res]
    L += ["", "## caption（pair）", ""] + [f"- {x['scene']}：{x['pair']['caption']}" for x in res]
    open(os.path.join(HERE, "plans.md"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
