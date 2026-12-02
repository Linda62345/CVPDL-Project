"""
B2-naive 對照組（experiments/REVIEW.md 建議 3）：母球直接瞄準 A 的中心推，其他（力道、caption、圖片）和 B2v2 完全相同。
用來檢查「規劃器算出的推法方向」本身有沒有貢獻。輸出 data/<場景>_B2naive.csv，並在 naive_angles.json 記錄兩者的方向差。
用法：goal-force/venv/bin/python twoGoal/experiments/07_plan_v2/make_naive_inputs.py
"""
import csv, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
rec = []
for f in sorted(os.listdir(os.path.join(HERE, "data"))):
    if not f.endswith("_B2v2.csv"):
        continue
    r = next(csv.DictReader(open(os.path.join(HERE, "data", f))))
    cx, cy, ax, ay = (float(r[k]) for k in ("projectile_coordx", "projectile_coordy", "target_coordx", "target_coordy"))  # y 向上
    naive = round(math.degrees(math.atan2(ay - cy, ax - cx)) % 360, 1)
    planned = float(r["projectile_force_angle"])
    r["projectile_force_angle"] = naive
    out = f.replace("_B2v2", "_B2naive")
    with open(os.path.join(HERE, "data", out), "w", newline="") as g:
        w = csv.DictWriter(g, fieldnames=list(r)); w.writeheader(); w.writerow(r)
    rec.append(dict(scene=f.split("_")[0], planned=planned, naive=naive, diff=round(abs((naive - planned + 180) % 360 - 180), 1)))
    print(rec[-1])
json.dump(rec, open(os.path.join(HERE, "naive_angles.json"), "w"), indent=1)
