"""
列出每一支「成功」的影片（rescore_all.json 的 final = 1：使用者看過的用使用者的判斷，其他用自動的 seq_ok），
附上：給模型的是直接力還是目標力、角度、力道、caption 類型、誰判斷的、檔案路徑。
輸出：results/success_videos.md（REVIEW.md 第九節引用）
用法：python3 twoGoal/experiments/08_verify_loop/success_table.py
"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
rows = json.load(open(os.path.join(HERE, "results", "rescore_all.json")))
KIND = {  # 條件 → (給模型的力, caption 類型)
    "arrowA_goal": ("目標力 1 個（光點在 A）", "goal：只寫方向"), "arrowA_order": ("目標力 1 個（光點在 A）", "order：只寫順序"),
    "arrowB_goal": ("目標力 1 個（光點在 B）", "goal：只寫方向"), "arrowB_order": ("目標力 1 個（光點在 B）", "order：只寫順序"),
    "dual_goal": ("目標力 2 個（A、B 各一，`--merge_rows`）", "goal：只寫方向"), "dual_order": ("目標力 2 個（A、B 各一，`--merge_rows`）", "order：只寫順序"),
    "dualnew": ("目標力 2 個（A、B 各一，`--merge_rows`）", "手寫路徑"),
    "B1": ("目標力 1 個（光點在 A）", "模擬結果"), "B2": ("直接力（推母球）", "模擬結果"),
    "B1v2": ("目標力 1 個（光點在 A）", "模擬結果"), "B1delay": ("目標力 1 個（光點在 A，延後才動）", "模擬結果"),
    "B2v2": ("直接力（推母球，規劃的方向）", "模擬結果"), "B2naive": ("直接力（推母球，瞄準 A 的中心）", "模擬結果"),
    "B2alt": ("直接力（推母球，替代目標的推法）", "模擬結果（替代目標）"), "B2orig": ("直接力（推母球，最佳努力推法）", "模擬結果"),
    "L": ("直接力（推母球，學習式規劃器的推法）", "沿用 07 B2v2"),
}
num = lambda pat, s: (float(m.group(1)) if (m := re.search(pat, s)) else None)
L = ["| # | 實驗 | 條件 | 場景 | seed | 給模型的力 | 角度 / 力道 | caption | 判斷 | 方向也對 @45° | 影片 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
k = 0
for r in rows:
    if not r["final"]:
        continue
    k += 1; f = r["file"]; kind, cap = KIND.get(r["cond"].replace("_pool4chain", ""), ("?", "?"))
    pf, pa = num(r"prj_force_(-?[\d.]+)", f), num(r"prj_angle_(-?[\d.]+)", f)
    tf, ta = num(r"tgt_indirect_force_(-?[\d.]+)", f), num(r"tgt_indirect_angle_(-?[\d.]+)", f)
    g2 = re.search(r"goal2_[\d.]+_[\d.]+_([\d.]+)_([\d.]+)", f)
    if pf is not None and pf > 0:
        ang = f"推 {pa:g}° / 力道 {pf:g}"
    else:
        ang = f"A 的光點 {ta:g}° / 力道 {tf:g}" if "光點在 B" not in kind else f"B 的光點 {ta:g}° / 力道 {tf:g}"
        if g2:
            ang += f"；B 的光點 {float(g2.group(2)):g}° / 力道 {float(g2.group(1)):g}"
    if r["cond"] == "B1delay" and (d := re.search(r"delay_(\d+)", f)):
        ang += f"（第 {d.group(1)} 幀才動）"
    who = "★ 使用者" if r["user"] else "自動（待確認）"
    L.append(f"| {k} | {r['exp']} | {r['cond']} | {r['scene']} | {r['seed']} | {kind} | {ang} | {cap} | {who} | {'✓' if r['dir45'] else '✗'} | `{f}` |")
summary = {}
for r in rows:
    if r["final"]:
        kind = KIND.get(r["cond"].replace("_pool4chain", ""), ("?",))[0]
        key = "直接力" if kind.startswith("直接力") else ("目標力 2 個" if "2 個" in kind else "目標力 1 個")
        summary[key] = summary.get(key, 0) + 1
tot = {}
for r in rows:
    kind = KIND.get(r["cond"].replace("_pool4chain", ""), ("?",))[0]
    key = "直接力" if kind.startswith("直接力") else ("目標力 2 個" if "2 個" in kind else "目標力 1 個")
    tot[key] = tot.get(key, 0) + 1
head = [f"# 每一支成功的影片（共 {k} 支，`success_table.py` 自動產生）", "",
        "成功 = 使用者的定義（順序對、兩顆球都有撞到、看起來合理）。★ = 使用者親自確認；「自動」= 驗證器 `seq_ok`，還沒有人看過。",
        "角度：度，y 向上（0° 右、90° 上）。影片路徑相對於 `twoGoal/experiments/`。", "",
        "依給模型的力分類：" + "、".join(f"{key} {summary.get(key, 0)}/{tot[key]} 支" for key in ("直接力", "目標力 1 個", "目標力 2 個")), ""]
open(os.path.join(HERE, "results", "success_videos.md"), "w").write("\n".join(head + L) + "\n")
print("\n".join(head + L))
