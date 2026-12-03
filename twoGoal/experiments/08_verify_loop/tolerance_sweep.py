"""以場景為單位的總表 + 方向容許誤差的敏感度（45° / 30° / 20°）。
涵蓋：07 的 B2v2、B2naive（8 個場景）、09 的 B2alt / B2orig（pool5、pool6b，以各自的目標判斷）。
輸出：results/scene_table.json、results/scene_table.md
用法：goal-force/venv/bin/python twoGoal/experiments/08_verify_loop/tolerance_sweep.py"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
from verifier import judge  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
ALT = {a["scene"]: a for a in json.load(open(os.path.join(EXP, "09_alt_goal", "alt_goals.json")))}
TAUS = (45, 30, 20)
ad = lambda a, b: abs((a - b + 180) % 360 - 180)


def vids():
    for tag in ("B2v2", "B2naive"):
        for v in sorted(glob.glob(os.path.join(EXP, "07_plan_v2", "outputs", "pool*", tag, "*seed_?.mp4"))):
            sc = os.path.basename(os.path.dirname(os.path.dirname(v))); p = PLANS[sc]
            yield tag, sc, v, p["goal_A"], p["goal_B"]
    for tag in ("B2alt", "B2orig"):
        for v in sorted(glob.glob(os.path.join(EXP, "09_alt_goal", "outputs", tag, "*seed_?.mp4"))):
            sc = "pool" + os.path.basename(v).split("_pool")[1].split("__")[0]
            if tag == "B2alt":
                k = ALT[sc]["generate"]; yield tag, sc, v, ALT[sc][k]["alt_A"], ALT[sc][k]["alt_B"]
            else:
                yield tag, sc, v, PLANS[sc]["goal_A"], PLANS[sc]["goal_B"]


rows = []
for tag, sc, v, gA, gB in vids():
    s = SUMM[f"{sc}_arrowA_goal"]; r = judge(v, s["C"], s["A"], s["B"], gA, gB, PLANS[sc]["r_px"])
    base = r["A_hit_by_cue"] and r["B_moved"] and r["order_ok"]
    eA = ad(r["dirA"], gA) if r["dirA"] is not None else 999; eB = ad(r["dirB"], gB) if r["dirB"] is not None else 999
    row = dict(tag=tag, scene=sc, seed=int(v[-5]), errA=round(eA, 1), errB=round(eB, 1), base=bool(base))
    for t in TAUS:
        row[f"ok{t}"] = int(bool(base and eA <= t and eB <= t))
    rows.append(row); print(row, flush=True)
json.dump(rows, open(os.path.join(HERE, "results", "scene_table.json"), "w"), indent=1)
L = ["| 條件 | 場景 | seed | A 誤差 | B 誤差 | 碰撞順序對 | 成功 @45° | @30° | @20° |", "|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    L.append(f"| {r['tag']} | {r['scene']} | {r['seed']} | {r['errA'] if r['errA'] < 999 else '—'} | {r['errB'] if r['errB'] < 999 else '—'} | {int(r['base'])} | {r['ok45']} | {r['ok30']} | {r['ok20']} |")
L += ["", "以場景為單位（場景裡任一支成功就算）：", "", "| 條件 | 場景數 | @45° | @30° | @20° |", "|---|---|---|---|---|"]
for tag in ("B2v2", "B2naive", "B2alt", "B2orig"):
    sc = sorted({r["scene"] for r in rows if r["tag"] == tag})
    L.append(f"| {tag} | {len(sc)} | " + " | ".join(str(sum(any(r[f'ok{t}'] for r in rows if r['tag'] == tag and r['scene'] == s) for s in sc)) for t in TAUS) + " |")
open(os.path.join(HERE, "results", "scene_table.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))
