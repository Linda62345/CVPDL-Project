"""
15 第 0 步（只用 CPU）：用現有影片檢查「分數程式」和「分數 < 門檻就停」對不對。

分數 = 08 verifier.py 的 score。
A. 所有完整影片（08 rescore_all.py 的範圍：01、02、03、05、07、09、10、11）打分數，對照使用者的判斷：
   使用者判成功的影片，分數有沒有都 ≥ 門檻（第 30 步很接近完整影片，所以用完整影片近似第 30 步）。
B. 有預覽的影片：第 20 步（60 支）、第 30 步（6 支，08 preview_B2v2）的分數 vs 同一支完整影片的分數。
C. 門檻 1.0–5.0：誤殺幾支使用者成功、停掉幾支失敗。
輸出：results/validate_score.json、results/validate_score.md
用法：goal-force/venv/bin/python twoGoal/experiments/15_physics_gf_step30/validate_score.py
"""
import glob, json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
V08 = os.path.join(EXP, "08_verify_loop"); sys.path.insert(0, V08)
from verifier import judge  # noqa: E402

# 08 rescore_all.py 的影片清單和設定（只取定義，不執行它的主程式）
src = open(os.path.join(V08, "rescore_all.py")).read().split("\nrows = []")[0]
src = src.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {V08!r}")
NS = {}; exec(compile(src, "rescore_all.py", "exec"), NS)
SUMM, PLANS, PAIR_B, USER, videos = NS["SUMM"], NS["PLANS"], NS["PAIR_B"], NS["USER"], NS["videos"]
os.makedirs(os.path.join(HERE, "results"), exist_ok=True)


def score(v, sc, gB=None):
    base = "pool4" if sc == "pool4chain" else sc
    s = SUMM[f"{base}_arrowA_goal"]; p = PLANS[base]
    r = judge(v, s["C"], s["A"], s["B"], p["goal_A"], gB if gB is not None else p["goal_B"], p["r_px"])
    return None if r is None else dict(score=r["score"], seq_ok=int(r["seq_ok"]))


def user_of(v, exp):
    rel = os.path.relpath(v, EXP); u = USER.get(rel) or USER.get(os.path.relpath(os.path.realpath(v), EXP))
    if u is None and exp == "07":
        u = USER.get(re.sub(r"outputs/pool\w+/", "outputs/", rel))
    return u["user_verdict"] if u else ""


# A. 完整影片
rows = []
for exp, cond, sc, seed, v in videos():
    gB = PAIR_B[sc] if (exp, cond) == ("11", "pair") else None
    r = score(v, sc, gB)
    if r is None: continue
    rows.append(dict(exp=exp, cond=cond, scene=sc, seed=seed, file=os.path.relpath(v, EXP), user=user_of(v, exp), gB=gB, **r, previews={}))
    print(exp, cond, sc, seed, r, rows[-1]["user"], flush=True)

# B. 預覽（同一支完整影片的檔名 + -preview_stepK）
byfile = {os.path.realpath(os.path.join(EXP, r["file"])): r for r in rows}
orphans = []
for pv in sorted(glob.glob(os.path.join(EXP, "**", "*preview_step*.mp4"), recursive=True)):
    k = int(re.search(r"preview_step(\d+)", pv).group(1))
    if k not in (20, 30): continue
    fin = os.path.realpath(re.sub(r"-preview_step\d+", "", pv))
    sc = re.search(r"step-3000_(pool\w+?)__", pv).group(1)
    r = byfile.get(fin)
    s = score(pv, sc, r["gB"] if r else None)
    if s is None: continue
    if r is not None:
        r["previews"][k] = s["score"]
    else:   # 沒有完整影片（第 20 步就停的，或只跑預覽）
        orphans.append(dict(file=os.path.relpath(pv, EXP), step=k, scene=sc, user=user_of(pv, ""), **s))

json.dump(dict(final=rows, preview_only=orphans), open(os.path.join(HERE, "results", "validate_score.json"), "w"), indent=1)

# ---------- 報告 ----------
succ = [r for r in rows if r["user"] == "success"]
fail_u = [r for r in rows if r["user"] in ("fail", "near_miss")]
nouser = [r for r in rows if not r["user"]]
L = ["# 15 第 0 步：分數程式和門檻的驗證（現有影片，CPU）", "",
     f"- 完整影片 {len(rows)} 支：使用者判成功 {len(succ)}、判失敗 {len(fail_u)}、沒看過 {len(nouser)}（沒看過的用自動 seq_ok 當參考）。",
     "", "## A. 使用者判成功的完整影片，分數", "", "| 實驗 | 條件 | 場景 | seed | 完整分數 | 第 20 步 | 第 30 步 |", "|---|---|---|---|---|---|---|"]
for r in sorted(succ, key=lambda r: r["score"]):
    L.append(f"| {r['exp']} | {r['cond']} | {r['scene']} | {r['seed']} | {r['score']} | {r['previews'].get(20, '—')} | {r['previews'].get(30, '—')} |")
L += ["", "## C. 門檻（用完整影片的分數，近似第 30 步）", "",
      "| 門檻 | 誤殺使用者成功 | 停掉使用者失敗 | 停掉沒看過且自動失敗 | 停掉沒看過但自動成功 |", "|---|---|---|---|---|"]
for t in (1.0, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0):
    st = lambda rs: sum(r["score"] < t for r in rs)
    L.append(f"| {t} | {st(succ)}/{len(succ)} | {st(fail_u)}/{len(fail_u)} | {st([r for r in nouser if not r['seq_ok']])}/{sum(not r['seq_ok'] for r in nouser)} | "
             f"{st([r for r in nouser if r['seq_ok']])}/{sum(r['seq_ok'] for r in nouser)} |")
L += ["", "## B. 預覽分數 vs 完整影片分數", ""]
for k in (20, 30):
    pr = [r for r in rows if k in r["previews"]]
    if not pr: continue
    d = np.array([r["previews"][k] - r["score"] for r in pr])
    agree = sum((r["previews"][k] >= 3.0) == (r["score"] >= 3.0) for r in pr)
    kill = [r for r in pr if r["previews"][k] < 3.0 and r["user"] == "success"]
    L.append(f"- 第 {k} 步（{len(pr)} 支）：和完整分數差的中位數 {np.median(np.abs(d)):.2f}；「≥ 3.0」判斷一致 {agree}/{len(pr)}；"
             f"誤殺使用者成功 {len(kill)}" + (f"（{', '.join(r['exp'] + ' ' + r['cond'] + ' ' + r['scene'] + ' s' + str(r['seed']) for r in kill)}）" if kill else ""))
if orphans:
    L += ["", "## 只有預覽、沒有完整影片的", "", "| 預覽 | 步 | 場景 | 分數 | 使用者 |", "|---|---|---|---|---|"]
    L += [f"| {os.path.basename(o['file'])[:60]}… | {o['step']} | {o['scene']} | {o['score']} | {o['user'] or '—'} |" for o in orphans]
open(os.path.join(HERE, "results", "validate_score.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
