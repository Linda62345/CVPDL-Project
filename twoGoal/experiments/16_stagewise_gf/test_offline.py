"""
16 離線測試（CPU）：
A. B 提早動的規則（B 開始動時，母球和 A 都離 B > 8r）在使用者判過的完整影片上：會不會誤殺使用者判成功的、抓不抓得到 r1_pool5。
B. 第 1 段的檢查（analyze.stage1）在現有的目標力影片（15 的 g…、07 B1v2）上：診斷分布、切點、量到的方向。
結果寫 results/offline_test.md。用法：python test_offline.py
"""
import csv, glob, json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import seg, analyze  # noqa: E402

E15 = os.path.join(EXP, "15_physics_gf_step30")
L = []


def labeled():
    out = []
    for r in csv.DictReader(open(os.path.join(EXP, "08_verify_loop", "human", "user_review.csv"))):
        v = os.path.join(EXP, r["file"])
        if r["user_verdict"] in ("success", "fail") and os.path.exists(v): out.append((f"{r['exp']} {r['tag']}", r["scene"], v, r["user_verdict"] == "success"))
    lab = json.load(open(os.path.join(E15, "results", "user_labels.json")))
    for f in ("bo", "bo_goal", "bo_both"):
        for l in open(os.path.join(E15, "results", f"{f}_trials.jsonl")):
            t = json.loads(l)
            if t["tid"] in lab and t.get("video"): out.append((f"15 {t['tid']}", t["scene"], os.path.join(EXP, t["video"]), bool(lab[t["tid"]])))
    return out


def earlyB(video, S):
    tr = seg.track(video, [S["C"], S["A"], S["B"]], S["r"])
    pc, pa, pb = tr
    bd, be, j, d = analyze.b_done(pb, [pc, pa], S["r"])
    return bd, be, d


L.append("# 16 離線測試\n\n## A. B 提早動（B 開始動時母球和 A 都離 B > 8r）\n")
L.append("| 影片 | 場景 | 使用者 | B 有動 | B 提早動 | 最近距離/r |\n|---|---|---|---|---|---|")
kill = miss = nfail = 0
for name, sc, v, ok in labeled():
    bd, be, d = earlyB(v, seg.scene(sc))
    kill += ok and be; nfail += not ok; miss += (not ok) and be
    L.append(f"| {name} | {sc} | {'成功' if ok else '失敗'} | {int(bd)} | {int(be)} | {d} |")
L.append(f"\n- 誤殺使用者判成功：{kill}；抓到使用者判失敗：{miss}/{nfail}\n")
print("\n".join(L[-1:]), flush=True)

L.append("## B. 第 1 段檢查在現有目標力影片上\n")
L.append("| 影片 | 場景 | 診斷 | 母球/A 開始動 | 提早距離/r | 切點 | A 量到 | 預測 B |\n|---|---|---|---|---|---|---|---|")
plans = json.load(open(os.path.join(HERE, "results", "plans16.json")))
vids = []
for l in open(os.path.join(E15, "results", "bo_goal_trials.jsonl")):
    t = json.loads(l)
    if t.get("video"): vids.append((t["tid"], t["scene"], os.path.join(EXP, t["video"])))
for v in sorted(glob.glob(os.path.join(EXP, "07_plan_v2", "outputs", "B1v2", "*seed_*.mp4"))):
    if re.search(r"__seed_\d+\.mp4$", v): vids.append(("07 B1v2 " + v.split("__seed_")[-1][:-4], re.search(r"(pool\w+?)__", v).group(1), v))
from collections import Counter
cnt = Counter()
for name, sc, v in vids:
    S = seg.scene(sc); c = plans[sc]["cands"][0]
    a = analyze.stage1(v, S, c); cnt[a["diag"]] += 1
    L.append(f"| {name} | {sc} | {a['diag']} | {a.get('onset_cue')}/{a.get('onset_A')} | {a.get('early_d')} | {a.get('cut')} | {a.get('thA_meas')} | {(a.get('pred') or {}).get('thB')} |")
L.append("\n- 診斷分布：" + "、".join(f"{k} {v}" for k, v in cnt.most_common()))
print(L[-1])
open(os.path.join(HERE, "results", "offline_test.md"), "w").write("\n".join(L) + "\n")
