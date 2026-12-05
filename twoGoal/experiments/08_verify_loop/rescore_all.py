"""
用使用者的成功定義（2026-12-04）重新評所有雙目標影片：
  主要：seq_ok = 母球最先動、母球碰到 A、之後 B 被撞（被母球或 A 撞）、B 有動；不要求方向（verifier.py）。
  次要：方向也對（A、B 都在 45° / 20° 內）。
  真人：08_verify_loop/human/user_review.csv 有判斷的影片，另外列出使用者的判斷。
範圍：01、02、03、05、07（含補跑）、09、10、11（已生成的；11 pair 的 B 方向對照換過的 B'）。06 是力道校準、08 的 preview_B2v2 和 07 逐像素相同，不重複算。
注意：01、02 的 pool1 用舊設計（353.4°），方向指標用的是新目標，所以 01、02 pool1 的方向指標不準；seq_ok 不受影響。
輸出：results/rescore_all.json、results/rescore_all.md
用法：goal-force/venv/bin/python twoGoal/experiments/08_verify_loop/rescore_all.py
"""
import csv, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
from verifier import judge  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
PAIR_B = {p["scene"]: p["pair"]["thB"] for p in json.load(open(os.path.join(EXP, "11_wm_plan", "plans.json")))}   # 11 配對：B 的目標換成 B'
USER = {}
for _r in csv.DictReader(open(os.path.join(HERE, "human", "user_review.csv"))):
    USER[_r["file"]] = _r
    USER.setdefault(re.sub(r"-preview_step\d+", "", _r["file"]), _r)   # 使用者看的是預覽時，判斷也套用到同一支的最後影片
MAIN = re.compile(r"step-3000_(pool\w+?)__.*__seed_(\d+)\.mp4$")
ad = lambda a, b: abs((a - b + 180) % 360 - 180)


def videos():
    for cap in ("goal", "order"):
        for v in sorted(glob.glob(os.path.join(EXP, "01_baseline", "outputs", cap, "*.mp4"))):
            m = MAIN.search(v)
            if m:
                A = SUMM[f"{m.group(1)}_arrowA_goal"]["A"]; tc = f"tgt_coords_{A[0] / 832:.2f}_{(480 - A[1]) / 480:.2f}"
                yield "01", f"arrow{'A' if tc in v else 'B'}_{cap}", m.group(1), int(m.group(2)), v
    for cap in ("goal", "order"):
        for v in sorted(glob.glob(os.path.join(EXP, "02_dual", "outputs", cap, "*.mp4"))):
            m = MAIN.search(v)
            if m:
                yield "02", f"dual_{cap}" + ("_pool4chain" if "tgt_indirect_angle_107.0" in v else ""), m.group(1), int(m.group(2)), v
    for v in sorted(glob.glob(os.path.join(EXP, "03_dual_new_prompt", "outputs", "*.mp4"))):
        m = MAIN.search(v)
        if m:
            yield "03", "dualnew", m.group(1), int(m.group(2)), v
    for tag in ("B1", "B2"):
        for v in sorted(glob.glob(os.path.join(EXP, "05_plan_to_video", "outputs", tag, "*.mp4"))):
            m = MAIN.search(v)
            if m:
                yield "05", tag, m.group(1), int(m.group(2)), v
    for v in sorted(glob.glob(os.path.join(EXP, "07_plan_v2", "outputs", "pool*", "*", "*.mp4"))):
        m = MAIN.search(v)
        if m:
            yield "07", os.path.basename(os.path.dirname(v)), m.group(1), int(m.group(2)), v
    for tag in ("B2alt", "B2orig"):
        for v in sorted(glob.glob(os.path.join(EXP, "09_alt_goal", "outputs", tag, "*.mp4"))):
            m = MAIN.search(v)
            if m:
                yield "09", tag, m.group(1), int(m.group(2)), v
    for v in sorted(glob.glob(os.path.join(EXP, "10_learned_planner", "videos", "outputs", "*", "*.mp4"))
                    + glob.glob(os.path.join(EXP, "10_learned_planner", "videos", "outputs", "*", "*", "*.mp4"))):
        m = MAIN.search(v)
        if m:
            yield "10", "L", m.group(1), int(m.group(2)), v
    for v in sorted(glob.glob(os.path.join(EXP, "11_wm_plan", "caption_ablation", "outputs", "*.mp4"))):
        m = MAIN.search(v)
        if m:
            yield "11", "capgeneric", m.group(1), int(m.group(2)), v
    for tag in ("main", "pair"):
        for v in sorted(glob.glob(os.path.join(EXP, "11_wm_plan", "outputs", tag, "*.mp4"))):
            m = MAIN.search(v)
            if m:
                yield "11", tag, m.group(1), int(m.group(2)), v


rows = []
for exp, cond, sc, seed, v in videos():
    base = "pool4" if sc == "pool4chain" else sc
    s = SUMM[f"{base}_arrowA_goal"]; p = PLANS[base]
    r = judge(v, s["C"], s["A"], s["B"], p["goal_A"], p["goal_B"], p["r_px"])
    rel = os.path.relpath(os.path.realpath(v), EXP)
    eA = ad(r["dirA"], p["goal_A"]) if r["dirA"] is not None else None
    gB = PAIR_B[sc] if (exp, cond) == ("11", "pair") else p["goal_B"]
    eB = ad(r["dirB"], gB) if r["dirB"] is not None else None
    strict = lambda t: int(bool(r["A_hit_by_cue"] and r["B_moved"] and r["order_ok"] and eA is not None and eB is not None and eA <= t and eB <= t))
    u = USER.get(os.path.relpath(v, EXP)) or USER.get(rel)
    if u is None and exp == "07":   # 07 第一批：pool4/、pool7/ 底下是從 outputs/<條件>/ 複製來的（12/04 把捷徑換成真的檔案）
        u = USER.get(re.sub(r"outputs/pool\w+/", "outputs/", os.path.relpath(v, EXP)))
    rows.append(dict(exp=exp, cond=cond, scene=sc, seed=seed, seq_ok=int(r["seq_ok"]), A_contact=int(r["A_contact"]), B_hit=int(r["B_hit"]),
                     B_moved=int(r["B_moved"]), errA=None if eA is None else round(eA, 1), errB=None if eB is None else round(eB, 1),
                     dir45=strict(45), dir20=strict(20), user=u["user_verdict"] if u else "",
                     final=(1 if u["user_verdict"] == "success" else 0) if u else int(r["seq_ok"]), file=os.path.relpath(v, EXP)))
    print(exp, cond, sc, seed, "seq", rows[-1]["seq_ok"], "dir45", rows[-1]["dir45"], "user", rows[-1]["user"], flush=True)
json.dump(rows, open(os.path.join(HERE, "results", "rescore_all.json"), "w"), indent=1)

groups = {}
for r in rows:
    groups.setdefault((r["exp"], r["cond"]), []).append(r)
L = ["# 所有雙目標影片：用使用者的成功定義重新評分（`rescore_all.py`，自動判斷）", "",
     "- **順序成功（主要）**：母球最先動 → 碰到 A → 之後 B 被母球或 A 撞到。不要求方向。",
     "- **方向也對（次要）**：A、B 的方向都在 45° / 20° 內（舊的嚴格定義）。",
     "- 「場景」欄：至少 1 支成功的場景數 / 場景數。",
     "- 這是驗證器的自動判斷；在使用者看過、判過成敗的 19 支影片上，自動的順序成功和使用者的判斷 15/19 一致（不一致：07 B2v2 pool1、07 B2naive pool5、07 B2naive pool7，驗證器判成功、使用者判失敗；11 pair pool7，驗證器沒抓到 B 被撞，使用者判成功）。使用者沒看過、自動判成功的影片列在 `human/README.md`，待確認。", "",
     "- **最終**：使用者看過的影片用使用者的判斷，其他用自動的順序成功。", "",
     "| 實驗 | 條件 | 影片 | 順序成功（自動） | 最終 | 場景（最終） | 方向也對 @45° | @20° |", "|---|---|---|---|---|---|---|---|"]
for (exp, cond), rs in sorted(groups.items()):
    scn = sorted({r["scene"] for r in rs}); ok_sc = sorted({r["scene"] for r in rs if r["final"]})
    L.append(f"| {exp} | {cond} | {len(rs)} | {sum(r['seq_ok'] for r in rs)} | {sum(r['final'] for r in rs)} | {len(ok_sc)}/{len(scn)}" + (f"（{'、'.join(ok_sc)}）" if ok_sc else "")
             + f" | {sum(r['dir45'] for r in rs)} | {sum(r['dir20'] for r in rs)} |")
L += ["", "## 每支影片", "", "| 實驗 | 條件 | 場景 | seed | 順序成功 | 碰到 A | B 被撞 | A 誤差 | B 誤差 | 方向 @45° | 使用者 | 最終 |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    L.append(f"| {r['exp']} | {r['cond']} | {r['scene']} | {r['seed']} | {r['seq_ok']} | {r['A_contact']} | {r['B_hit']} | {r['errA'] if r['errA'] is not None else '—'} | "
             f"{r['errB'] if r['errB'] is not None else '—'} | {r['dir45']} | {r['user']} | {r['final']} |")
open(os.path.join(HERE, "results", "rescore_all.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L[:40]))
