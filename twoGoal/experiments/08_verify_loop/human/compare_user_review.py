"""
2026-12-04 使用者親自看影片，挑出「成功或還不錯」的 11 項（第 7 項是整個資料夾 = 2 支）；實驗 10 跑完後又加了 3 支（#12–14）。
這裡把使用者的判斷記成 user_review.csv，並用驗證器（45° / 30° / 20°）重判同一支影片來對照。
注意：使用者只列了「成功或不錯」的影片；沒列到的影片不代表使用者判為失敗（可能沒看）。
用法：goal-force/venv/bin/python twoGoal/experiments/08_verify_loop/human/compare_user_review.py
"""
import csv, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); V = os.path.dirname(HERE); EXP = os.path.dirname(V); sys.path.insert(0, V)
from verifier import judge  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
P = "step-3000_{s}__prj_coords_{pc}__tgt_coords_{tc}__prj_mass_-1.0__tgt_mass_-1.0__{rest}"
C8 = dict(pc="0.52_0.88", tc="0.79_0.60"); C7 = dict(pc="0.60_0.60", tc="0.46_0.85"); C4 = dict(pc="0.40_0.31", tc="0.75_0.55")
C2 = dict(pc="0.55_0.21", tc="0.75_0.50"); C1 = dict(pc="0.51_0.67", tc="0.35_0.42")
ITEMS = [  # (編號, 實驗, 條件, 場景, seed, 相對路徑, 使用者的判斷, 使用者原話)
    (1, "07", "B1v2", "pool4", 2, "07_plan_v2/outputs/B1v2/" + P.format(s="pool4", rest="prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_310.7__tgt_indirect_angle_351.6__seed_2.mp4", **C4), "success", ""),
    (2, "02", "dual_order", "pool8", 0, "02_dual/outputs/order/" + P.format(s="pool8", rest="prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_100.0__tgt_indirect_angle_215.3__goal2_0.40_0.12_100.0_215.3__seed_0.mp4", **C8), "success", ""),
    (3, "03", "dualnew", "pool8", 0, "03_dual_new_prompt/outputs/" + P.format(s="pool8", rest="prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_100.0__tgt_indirect_angle_215.3__goal2_0.40_0.12_100.0_215.3__seed_0.mp4", **C8), "success", ""),
    (4, "05", "B1", "pool8", 0, "05_plan_to_video/outputs/B1/" + P.format(s="pool8", rest="prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_268.4__tgt_indirect_angle_215.8__seed_0.mp4", **C8), "success", ""),
    (5, "05", "B2", "pool7", 0, "05_plan_to_video/outputs/B2/" + P.format(s="pool7", rest="prj_force_70.6__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C7), "success", ""),
    (6, "07", "B2v2", "pool7", 2, "07_plan_v2/outputs/B2v2/" + P.format(s="pool7", rest="prj_force_391.4__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_2.mp4", **C7), "success", "不完全對 但是滿有趣的；12/04 使用者：先算對"),
    (7, "07", "B2v2", "pool8", 0, "07_plan_v2/outputs/pool8/B2v2/" + P.format(s="pool8", rest="prj_force_400.0__prj_angle_16.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C8), "success", "（列了整個 pool8 資料夾；12/04 使用者確認兩支都算）"),
    (7, "07", "B2naive", "pool8", 0, "07_plan_v2/outputs/pool8/B2naive/" + P.format(s="pool8", rest="prj_force_400.0__prj_angle_328.9__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C8), "fail", "12/04 第一輪算成功（整個 pool8 資料夾）；12/04 第三輪重看：沒有成功"),
    (8, "07", "B2naive", "pool2", 0, "07_plan_v2/outputs/pool2/B2naive/" + P.format(s="pool2", rest="prj_force_400.0__prj_angle_41.6__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C2), "success", ""),
    (9, "08", "preview_B2v2", "pool7", 2, "08_verify_loop/outputs/preview_B2v2/" + P.format(s="pool7", rest="prj_force_391.4__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_2.mp4", **C7), "success", ""),
    (10, "10", "L", "pool2", 0, "10_learned_planner/videos/outputs/pool2/L/" + P.format(s="pool2", rest="prj_force_400.0__prj_angle_46.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0-preview_step20.mp4", **C2), "success", "有點糊掉但是算成功（第 20 步預覽）"),
    (11, "10", "L", "pool1", 0, "10_learned_planner/videos/outputs/pool1/L/" + P.format(s="pool1", rest="prj_force_400.0__prj_angle_220.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C1), "near_miss", "感覺再推大力一點就成功，路線很好"),
    # 12/04 第二輪：實驗 10 跑完後，使用者看完列出的成功影片
    (12, "10", "L", "pool7", 0, "10_learned_planner/videos/outputs/pool7/L/" + P.format(s="pool7", rest="prj_force_391.4__prj_angle_131.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C7), "success", "（12/04 第二輪）"),
    (13, "10", "L", "pool8", 0, "10_learned_planner/videos/outputs/pool8/L/" + P.format(s="pool8", rest="prj_force_400.0__prj_angle_15.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C8), "success", "（12/04 第二輪；預覽和最後影片都列了）"),
    (14, "10", "L", "pool2", 0, "10_learned_planner/videos/outputs/pool2/L/" + P.format(s="pool2", rest="prj_force_400.0__prj_angle_44.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C2), "success", "（12/04 第二輪）"),
    # 12/04 第三輪：使用者重看 07 的資料夾
    (15, "07", "B2v2", "pool1", 0, "07_plan_v2/outputs/pool1/B2v2/" + P.format(s="pool1", rest="prj_force_400.0__prj_angle_189.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4", **C1), "fail", "我剛剛去看 沒有成功（驗證器自動判成功）"),
]
ad = lambda a, b: abs((a - b + 180) % 360 - 180)
rows = []
for no, exp, tag, sc, seed, rel, verdict, quote in ITEMS:
    v = os.path.join(EXP, rel); s = SUMM[f"{sc}_arrowA_goal"]; p = PLANS[sc]
    row = dict(no=no, exp=exp, tag=tag, scene=sc, seed=seed, user_verdict=verdict, user_note=quote, file=rel, exists=os.path.exists(v))
    if row["exists"]:
        r = judge(v, s["C"], s["A"], s["B"], p["goal_A"], p["goal_B"], p["r_px"])
        eA = ad(r["dirA"], p["goal_A"]) if r["dirA"] is not None else None
        eB = ad(r["dirB"], p["goal_B"]) if r["dirB"] is not None else None
        base = r["A_hit_by_cue"] and r["B_moved"] and r["order_ok"]
        row.update(auto_cue_first=int(r["cue_first"]), auto_A_hit_by_cue=int(r["A_hit_by_cue"]), auto_B_moved=int(r["B_moved"]), auto_order_ok=int(r["order_ok"]),
                   auto_errA=None if eA is None else round(eA, 1), auto_errB=None if eB is None else round(eB, 1),
                   **{f"auto_ok{t}": int(bool(base and eA is not None and eB is not None and eA <= t and eB <= t)) for t in (45, 30, 20)})
    rows.append(row); print(row, flush=True)
with open(os.path.join(HERE, "user_review.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r))); w.writeheader(); w.writerows(rows)
