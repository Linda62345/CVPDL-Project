"""
E4 影片驗證：用 08 的驗證器判斷 B2alt（替代目標）和 B2orig（pool5 原始目標）的影片。
每支影片同時用「使用者目標」和「替代目標」判斷；另外看第 20 步預覽的判斷和最後影片是否一致。
輸出：results/alt_eval.json、results/alt_eval.md
用法：goal-force/venv/bin/python twoGoal/experiments/09_alt_goal/eval_alt.py
"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
from verifier import judge  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
ALT = {a["scene"]: a for a in json.load(open(os.path.join(HERE, "alt_goals.json")))}
K = ["cue_first", "A_hit_by_cue", "A_dir_ok", "B_moved", "B_dir_ok", "order_ok", "both_ok"]


def main():
    rows = []
    for tag in ("B2alt", "B2orig"):
        for v in sorted(glob.glob(os.path.join(HERE, "outputs", tag, "*__seed_[0-9].mp4"))):
            b = os.path.basename(v)[:-4]; scene = "pool" + b.split("_pool")[1].split("__")[0]; seed = int(b.rsplit("_", 1)[1])
            s = SUMM[f"{scene}_arrowA_goal"]; a = ALT[scene]; q = a[a["generate"]]
            r_px = next(p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json"))) if p["scene"] == scene)["r_px"]
            row = dict(tag=tag, scene=scene, seed=seed)
            for goal, (tA, tB) in (("user", (a["goal_A"], a["goal_B"])), ("alt", (q["alt_A"], q["alt_B"]))):
                r = judge(v, s["C"], s["A"], s["B"], tA, tB, r_px)
                row[goal] = {k: int(r[k]) for k in K} | dict(dirA=r["dirA"], dirB=r["dirB"], score=r["score"])
                pv = os.path.join(HERE, "outputs", tag, f"{b}-preview_step20.mp4")
                if os.path.exists(pv):
                    rp = judge(pv, s["C"], s["A"], s["B"], tA, tB, r_px)
                    row[goal]["preview20_both_ok"] = int(rp["both_ok"])
            rows.append(row); print(json.dumps(row), flush=True)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(rows, open(os.path.join(HERE, "results", "alt_eval.json"), "w"), indent=1)
    L = ["| 條件 | 場景 | seed | 母球先動 | A 被母球撞 | A 方向對（替代 / 使用者） | B 有動 | B 方向對（替代 / 使用者） | 雙目標成功（替代 / 使用者） | 第 20 步預覽一致 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        al, us = r["alt"], r["user"]
        L.append(f"| {r['tag']} | {r['scene']} | {r['seed']} | {al['cue_first']} | {al['A_hit_by_cue']} | {al['A_dir_ok']} / {us['A_dir_ok']} | {al['B_moved']} | "
                 f"{al['B_dir_ok']} / {us['B_dir_ok']} | {al['both_ok']} / {us['both_ok']} | {int(al.get('preview20_both_ok', -1) == al['both_ok'])} |")
    open(os.path.join(HERE, "results", "alt_eval.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
