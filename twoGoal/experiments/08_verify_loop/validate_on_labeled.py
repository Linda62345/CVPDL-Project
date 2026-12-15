"""
E2：用已經人工評分的影片檢查驗證器準不準。
- 05_plan_to_video 的 B1、B2（16 支，results/results.csv）
- 03_dual_new_prompt（8 支，results/results.csv）
比對欄位：cue_moves_first、A_hit_by_cue、A_dir_ok、B_hit（≥1 算有）、B_dir_ok、both_ok。人工標「1*」（A 自己動）視為 A_dir_ok=1。
輸出：results/validation.json、results/validation.csv
用法：goal-force/venv/bin/python twoGoal/experiments/08_verify_loop/validate_on_labeled.py
"""
import csv, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from verifier import judge  # noqa: E402

SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
DN = {d["scene"]: d for d in json.load(open(os.path.join(EXP, "03_dual_new_prompt", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "05_plan_to_video", "plans.json")))}


def scene_geom(scene):
    s = SUMM[f"{scene}_arrowA_goal"]
    return s["C"], s["A"], s["B"], DN[scene]["A_angle"], DN[scene]["B_angle"], PLANS[scene]["r_px"]


def video_for(exp_dir, sub, csv_name):
    for line in open(os.path.join(exp_dir, sub, "timings.jsonl")):
        e = json.loads(line)
        if e.get("event") == "video" and os.path.basename(e["csv"]) == csv_name:
            return os.path.join(exp_dir, sub, os.path.basename(e["video"]))
    return None


def b(v):
    return 1 if str(v).rstrip("*") not in ("", "0", "0.0") and float(str(v).rstrip("*")) >= 1 else 0


def main():
    items = []
    for r in csv.DictReader(open(os.path.join(EXP, "05_plan_to_video", "results", "results.csv"))):
        items.append((r, os.path.join(EXP, "05_plan_to_video"), f"outputs/{r['tag']}", f"{r['scene']}_{r['tag']}.csv", r["tag"]))
    for r in csv.DictReader(open(os.path.join(EXP, "03_dual_new_prompt", "results", "results.csv"))):
        items.append((r, os.path.join(EXP, "03_dual_new_prompt"), "outputs", f"{r['scene']}_dualnew.csv", "dualnew"))
    pairs = {"cue_moves_first": "cue_first", "A_hit_by_cue": "A_hit_by_cue", "A_dir_ok": "A_dir_ok",
             "B_hit": "B_moved", "B_dir_ok": "B_dir_ok", "both_ok": "both_ok"}
    rows = []
    for r, ed, sub, cname, tag in items:
        v = video_for(ed, sub, cname)
        C, A, B, thA, thB, rpx = scene_geom(r["scene"])
        res = judge(v, C, A, B, thA, thB, rpx)
        row = dict(scene=r["scene"], tag=tag)
        for hk, ak in pairs.items():
            row[f"human_{hk}"] = b(r[hk]); row[f"auto_{hk}"] = int(res[ak])
        row.update(score=res["score"], dirA=res["dirA"], dirB=res["dirB"], onsets=(res["onset_C"], res["onset_A"], res["onset_B"]))
        rows.append(row)
        print(row, flush=True)
    acc = {hk: round(sum(x[f"human_{hk}"] == x[f"auto_{hk}"] for x in rows) / len(rows), 3) for hk in pairs}
    both_h = [x for x in rows if x["human_both_ok"]]
    out = dict(n=len(rows), accuracy=acc,
               both_ok_human=sum(x["human_both_ok"] for x in rows), both_ok_auto=sum(x["auto_both_ok"] for x in rows),
               both_ok_recall=round(sum(x["auto_both_ok"] for x in both_h) / max(len(both_h), 1), 3),
               false_positive=sum(1 for x in rows if x["auto_both_ok"] and not x["human_both_ok"]))
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(dict(summary=out, rows=rows), open(os.path.join(HERE, "results", "validation.json"), "w"), indent=1)
    with open(os.path.join(HERE, "results", "validation.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); [w.writerow(x) for x in rows]
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
