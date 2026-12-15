"""
11：GF-WM 準不準？用 53 支直接力影片檢查：world model 預測的 p_seq vs 影片實際的成敗（final：使用者看過用使用者的，其他用驗證器）。
對照：07 的模擬器（真實物理，影片尺度）在同一個推的方向上，是否預測「母球先撞 A、B 被撞、碰邊 ≤ 2」。
輸出：results/validate.md
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(EXP, "10_learned_planner"))
from gfwm import predict, parse_caption  # noqa: E402
from gen_data import simulate_scene  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
yup = lambda p: (p[0], 480 - p[1])


def auc(s, y):
    s, y = np.asarray(s), np.asarray(y); pos, neg = s[y == 1], s[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    return float(np.mean([(p > q) + 0.5 * (p == q) for p in pos for q in neg]))


meta = json.load(open(os.path.join(HERE, "data", "meta.json")))
cache = {}; rows = []
for m in meta:
    sc = m["scene"]; s = SUMM[f"{sc}_arrowA_goal"]; p = PLANS[sc]; r = p["r_px"]
    C, A, B = yup(s["C"]), yup(s["A"]), yup(s["B"])
    capA, capB, kind = parse_caption(os.path.join(EXP, m["file"][:-4] + "-text.json"))
    w = predict(C, A, B, r, m["push_angle"], p["goal_A"], p["goal_B"], capA, capB, kind)
    if sc not in cache:
        v, cu, _, _ = simulate_scene(np.array(C), np.array(A), np.array(B), r); cache[sc] = (v, cu)
    v, cu = cache[sc]; ia = int(round(m["push_angle"])) % 360
    old = bool(v.reshape(360, 10)[ia].any())
    rows.append(dict(scene=sc, exp=m["exp"], cond=m["cond"], phi=m["push_angle"], y=int(m["final"]), p_seq=w["p_seq"], p_full=w["p_full"], old=int(old)))
y = [r["y"] for r in rows]
a_new = auc([r["p_seq"] for r in rows], y); a_old = auc([r["old"] for r in rows], y)
acc_new = np.mean([(r["p_seq"] >= 0.5) == r["y"] for r in rows]); acc_old = np.mean([r["old"] == r["y"] for r in rows])
L = ["# GF-WM 準不準（53 支直接力影片）", "",
     f"- 影片實際成功（你的定義）：{sum(y)}/{len(y)}",
     f"- **GF-WM**（量自 Goal Force 影片的規則）：AUC {a_new:.2f}，以 p_seq ≥ 0.5 判斷的準確率 {acc_new:.2f}",
     f"- **07 的模擬器**（真實物理）：AUC {a_old:.2f}，準確率 {acc_old:.2f}",
     "- 注意：GF-WM 的參數是從這 53 支影片量出來的（同一批資料），這是訓練集上的表現，會偏樂觀。參數是全部場景共用的中位數（不是每個場景各調一次），所以過度貼合的程度有限，但真正的檢驗是 11 新跑的影片。", "",
     "| 場景 | 實驗 | 條件 | 推的角度 | 影片成功 | GF-WM p_seq | GF-WM p_full | 07 模擬器說可行 |", "|---|---|---|---|---|---|---|---|"]
for r in sorted(rows, key=lambda r: (r["scene"], r["exp"])):
    L.append(f"| {r['scene']} | {r['exp']} | {r['cond']} | {r['phi']:.1f} | {r['y']} | {r['p_seq']:.2f} | {r['p_full']:.2f} | {r['old']} |")
os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
open(os.path.join(HERE, "results", "validate.md"), "w").write("\n".join(L) + "\n")
json.dump(rows, open(os.path.join(HERE, "results", "validate.json"), "w"), indent=1)
print("\n".join(L[:7]))
from collections import defaultdict
g = defaultdict(list)
for r in rows: g[r["scene"]].append(r)
for sc, rs in sorted(g.items()):
    print(sc, "video", sum(r["y"] for r in rs), "/", len(rs), " mean p_seq on success", np.mean([r["p_seq"] for r in rs if r["y"]] or [np.nan]).round(2), " on fail", np.mean([r["p_seq"] for r in rs if not r["y"]] or [np.nan]).round(2))
