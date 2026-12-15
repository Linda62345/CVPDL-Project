"""
E1b：提早驗證。對 outputs/preview_B2v2/ 的每支影片，
用同一個驗證器分別判斷第 5/10/15/20/30 步的預覽與最後影片，看預覽的判斷和最後影片一致到第幾步。
另外檢查最後影片和 07_plan_v2 同 seed 的 B2v2 影片是否相同（加 hook 不應改變結果）。
輸出：results/preview.json、results/preview.md
用法：goal-force/venv/bin/python twoGoal/experiments/08_verify_loop/eval_preview.py
"""
import glob, json, os, sys
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from verifier import judge  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
OUT = os.path.join(HERE, "outputs", "preview_B2v2"); REF = os.path.join(EXP, "07_plan_v2", "outputs", "B2v2")
STEPS = [5, 10, 15, 20, 30]
KEYS = ["cue_first", "A_hit_by_cue", "A_dir_ok", "B_moved", "B_dir_ok", "order_ok", "both_ok"]


def frames(p):
    vc = cv2.VideoCapture(p); fs = []
    while True:
        ok, f = vc.read()
        if not ok:
            return np.array(fs, dtype=np.float32)
        fs.append(f)


def main():
    rows = []
    for final in sorted(glob.glob(os.path.join(OUT, "*__seed_[0-9].mp4"))):
        base = os.path.basename(final)[:-4]; scene = base.split("_")[1].split("__")[0] if False else base.split("_pool")[1].split("__")[0]
        scene = "pool" + scene; seed = int(base.rsplit("_", 1)[1])
        s = SUMM[f"{scene}_arrowA_goal"]; p = PLANS[scene]
        J = lambda v: judge(v, s["C"], s["A"], s["B"], p["goal_A"], p["goal_B"], p["r_px"])
        fin = J(final)
        ref = os.path.join(REF, os.path.basename(final))
        same = None
        if os.path.exists(ref):
            a, b = frames(final), frames(ref)
            same = round(float(np.abs(a - b).mean()), 3) if a.shape == b.shape else "shape"
        row = dict(scene=scene, seed=seed, final={k: int(fin[k]) for k in KEYS} | dict(score=fin["score"], dirA=fin["dirA"], dirB=fin["dirB"]),
                   final_vs_07_mean_abs_diff=same, steps={})
        for k in STEPS:
            pv = os.path.join(OUT, f"{base}-preview_step{k}.mp4")
            r = J(pv)
            row["steps"][k] = {kk: int(r[kk]) for kk in KEYS} | dict(score=r["score"], dirA=r["dirA"], dirB=r["dirB"],
                                                                     agree_both=int(r["both_ok"] == fin["both_ok"]),
                                                                     agree_sub=round(np.mean([r[kk] == fin[kk] for kk in KEYS[:-1]]), 3))
        rows.append(row); print(json.dumps(row), flush=True)
    summ = {k: dict(agree_both=round(np.mean([r["steps"][k]["agree_both"] for r in rows]), 3),
                    agree_sub=round(np.mean([r["steps"][k]["agree_sub"] for r in rows]), 3)) for k in STEPS}
    json.dump(dict(rows=rows, summary=summ), open(os.path.join(HERE, "results", "preview.json"), "w"), indent=1)
    L = ["| 場景 | seed | 最後影片 both_ok | " + " | ".join(f"第{k}步" for k in STEPS) + " | 和 07 同 seed 差異 |", "|---" * (4 + len(STEPS)) + "|"]
    for r in rows:
        cells = [f"{r['steps'][k]['both_ok']}（A {r['steps'][k]['dirA']}°, B {r['steps'][k]['dirB']}°）" for k in STEPS]
        L.append(f"| {r['scene']} | {r['seed']} | {r['final']['both_ok']}（A {r['final']['dirA']}°, B {r['final']['dirB']}°） | " + " | ".join(cells) + f" | {r['final_vs_07_mean_abs_diff']} |")
    L += ["", "| 步數 | both_ok 和最後影片一致 | 子條件一致率 |", "|---|---|---|"]
    L += [f"| {k} | {summ[k]['agree_both']} | {summ[k]['agree_sub']} |" for k in STEPS]
    open(os.path.join(HERE, "results", "preview.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
