"""把每個實驗實際餵給 Goal Force 的輸入（CSV）整理成一張表：推的角度、力道、目標力角度、caption。
輸出：INPUTS_TABLE.md。用法：python3 twoGoal/experiments/dump_inputs.py"""
import csv, glob, os
HERE = os.path.dirname(os.path.abspath(__file__))
EXPS = [("01_baseline", "baseline：單一箭頭"), ("02_dual", "dual：兩個光點"), ("03_dual_new_prompt", "dual + 路徑 caption"),
        ("05_plan_to_video", "規劃 → 影片（B1 目標力 / B2 直接力）"), ("06_force_calibration", "力道校準"),
        ("07_plan_v2", "規劃器 v2（B2v2、B2naive、B1v2、B1delay）"), ("09_alt_goal", "替代目標"), ("10_learned_planner/videos", "學習式規劃器（L0、L1）")]
f = lambda v: "—" if v in (None, "", "-1", "-1.0") else v
L = ["# 每個實驗的輸入（自動產生，`dump_inputs.py`）", "",
     "角度：度，畫面座標、y 向上（0° = 往右、90° = 往畫面上方、180° = 往左、270° = 往下）。",
     "「母球推的角度 / 力道」= 直接力（projectile force）；「光點角度 / 力道」= 目標力（goal force，畫在 A 或 B 上的光點）。— 表示沒有用。", ""]
for d, title in EXPS:
    L += [f"## {d}：{title}", "", "| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |", "|---|---|---|---|---|---|---|"]
    for p in sorted(glob.glob(os.path.join(HERE, d, "data", "*.csv"))):
        for r in csv.DictReader(open(p)):
            tgt = f"({r['target_coordx']}, {r['target_coordy']})" if f(r.get("target_indirect_force_angle")) != "—" else "—"
            extra = f"（光點延後到第 {r['target_start_frame']} 幀）" if r.get("target_start_frame") else ""
            L.append(f"| {os.path.basename(p)} | {f(r['projectile_force_angle'])} | {f(r['projectile_force_magnitude'])} | {f(r['target_indirect_force_angle'])} | "
                     f"{f(r['target_indirect_force_magnitude'])} | {tgt}{extra} | {r['caption']} |")
    L.append("")
open(os.path.join(HERE, "INPUTS_TABLE.md"), "w").write("\n".join(L) + "\n")
print(len(L), "lines")
