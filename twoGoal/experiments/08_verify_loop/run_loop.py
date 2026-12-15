"""
E1：驗收迴圈（simulate → generate N 支 → verify → 選一支）。
對 07_plan_v2 的每個「條件 × 場景」（B2v2、B1v2、B1delay × pool4、pool7），用 seed 0/1/2 生成的 3 支候選影片：
- 驗證器（verifier.py）幫每支打分數、判斷 both_ok；
- 比較三種挑法：
    random@1  = 隨機挑 1 支的期望成功率（= 3 支的平均）
    verify@N  = 驗證器在前 N 支裡挑分數最高的那支，它是否真的成功（N = 1, 2, 3）
    oracle@N  = 前 N 支裡至少有一支成功（上限）
- 「真的成功」先用驗證器的 both_ok；人工評分完成後（results/human_labels.csv）會改用人工標籤。
輸出：results/loop.json、results/loop.md
用法：goal-force/venv/bin/python twoGoal/experiments/08_verify_loop/run_loop.py
"""
import csv, glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from verifier import judge  # noqa: E402

V2 = os.path.join(EXP, "07_plan_v2")
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(V2, "plans.json")))}
TAGS = ["B2v2", "B1v2", "B1delay", "B2naive"]  # B2naive：母球直接瞄準 A 的中心（對照組）
HUMAN = os.path.join(HERE, "results", "human_labels.csv")


def main():
    human = {}
    if os.path.exists(HUMAN):
        for r in csv.DictReader(open(HUMAN)):
            human[(r["tag"], r["scene"], int(r["seed"]))] = int(r["both_ok"])
    rows = []
    # 2026-12-03 起 07 的影片放在 outputs/<場景>/<條件>/（pool4、pool7 原本是指向原檔的 symbolic link，12/04 換成真的檔案複本）
    for tag, tl in [(t, f) for t in TAGS for f in sorted(glob.glob(os.path.join(V2, "outputs", "pool*", t, "timings.jsonl")))]:
        for line in open(tl):
            e = json.loads(line)
            if e.get("event") != "video":
                continue
            scene = os.path.basename(e["csv"]).split("_")[0]
            s = SUMM[f"{scene}_arrowA_goal"]; p = PLANS[scene]
            v = os.path.join(os.path.dirname(tl), os.path.basename(e["video"]))
            if not os.path.exists(v):
                continue
            res = judge(v, s["C"], s["A"], s["B"], p["goal_A"], p["goal_B"], p["r_px"])
            pv = v[:-4] + "-preview_step20.mp4"
            p20 = int(judge(pv, s["C"], s["A"], s["B"], p["goal_A"], p["goal_B"], p["r_px"])["both_ok"]) if os.path.exists(pv) else None
            truth = human.get((tag, scene, int(e["seed"])), int(res["both_ok"]))
            rows.append(dict(tag=tag, scene=scene, seed=int(e["seed"]), score=res["score"], auto_both_ok=int(res["both_ok"]),
                             truth_both_ok=truth, truth_source="human" if (tag, scene, int(e["seed"])) in human else "auto",
                             dirA=res["dirA"], dirB=res["dirB"], plan_feasible=bool(PLANS[scene]["both_ok"]), cushions=PLANS[scene]["max_cushions"], onsets=[res["onset_C"], res["onset_A"], res["onset_B"]],
                             preview20_both_ok=p20, video=os.path.basename(v)))
            print(rows[-1], flush=True)
    groups = {}
    for r in rows:
        groups.setdefault((r["tag"], r["scene"]), []).append(r)
    table = []
    for (tag, scene), rs in sorted(groups.items()):
        rs = sorted(rs, key=lambda r: r["seed"])
        t = dict(tag=tag, scene=scene, n=len(rs), random_at1=round(float(np.mean([r["truth_both_ok"] for r in rs])), 3))
        for N in range(1, len(rs) + 1):
            cand = rs[:N]
            best = max(cand, key=lambda r: r["score"])
            t[f"verify_at{N}"] = best["truth_both_ok"]
            t[f"oracle_at{N}"] = int(any(r["truth_both_ok"] for r in cand))
        table.append(t)
    agg = {}
    for tag in TAGS:
        ts = [t for t in table if t["tag"] == tag]
        if not ts:
            continue
        agg[tag] = {k: round(float(np.mean([t[k] for t in ts if k in t])), 3) for k in ts[0] if k not in ("tag", "scene", "n")}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(dict(rows=rows, table=table, summary=agg), open(os.path.join(HERE, "results", "loop.json"), "w"), indent=1)
    lines = ["| 條件 | 場景 | random@1 | verify@1 | verify@2 | verify@3 | oracle@3 |", "|---|---|---|---|---|---|---|"]
    for t in table:
        lines.append(f"| {t['tag']} | {t['scene']} | {t['random_at1']} | {t.get('verify_at1','')} | {t.get('verify_at2','')} | {t.get('verify_at3','')} | {t.get('oracle_at3','')} |")
    open(os.path.join(HERE, "results", "loop.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines)); print(json.dumps(agg, indent=1))


if __name__ == "__main__":
    main()
