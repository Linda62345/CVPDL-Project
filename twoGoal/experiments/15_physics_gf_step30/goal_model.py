"""
15 的第二種做法：**目標力加在 A 上**（Goal Force 原本的用法：只說 A 要往哪走，母球怎麼動由模型自己決定）。
這個檔案做直接力的第 1–3 步：資料表 → 規律（leave-one-scene-out）→ 先驗。只用 01–11 的影片。

資料：目標力只加在 A 上的舊影片：01 arrowA_goal、arrowA_order（力道 100）、05 B1、07 B1v2。
  不用 07 B1delay（光點延後出現，超出訓練範圍）、02 / 03（同時兩個目標力）、01 arrowB（目標力在 B 上）。
動作：目標力的角度 θg（A 要往哪走）；caption 的 A 方向詞 = 最接近 θg 的詞（第 2 步：方向一致時 A 才照著走），B 方向詞 = θB。
開侖場景（使用者 12/09）：A 往 θg（θA 附近）走，母球撞 A 後再去撞 B，caption 照原本開侖的寫法。
規律（每一段一個，跟場景無關）：
 1. 母球有沒有先動、去碰到 A（模型自己規劃母球）：依「切球角」= |θg − (C→A 的方向)| 分三段
    （< 60°：物理上母球推得出來；60–90°：很薄；≥ 90°：物理上推不出來）。
 2. A 的方向：跟著 θg（差 ≤ 45°）或亂走；跟著時的誤差 σ_g。
 3. 第二段：A 或母球往 B 走 → B 被撞的機率，沿用直接力第 2 步的 B_in / B_out（同一個 leave-one-scene-out）。
P(順序成功 | θg) = P(母球先動並碰到 A) × [p_in · B_in + (1 − p_in) · B_out]，p_in = A 的方向落在往 B 的容許角度內的機率。
輸出：results/goal_table.json / .md、results/goal_rules.md、results/goal_prior.json
用法：goal-force/venv/bin/python twoGoal/experiments/15_physics_gf_step30/goal_model.py
"""
import glob, json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
import physics as PH  # noqa: E402
import gf_rules as GR  # noqa: E402

FOLLOW = 45.0; SIG0, N_SIG0 = 30.0, 2
sd = PH.sdiff
RE = re.compile(r"step-3000_(pool\w+?)__.*tgt_coords_([\d.]+)_([\d.]+)__.*prj_force_([\-\d.]+)__.*tgt_indirect_force_([\-\d.]+)__tgt_indirect_angle_([\-\d.]+)__seed_(\d+)\.mp4$")


def videos():
    pats = [("01", "arrowA_goal", "01_baseline/outputs/goal/*.mp4"), ("01", "arrowA_order", "01_baseline/outputs/order/*.mp4"),
            ("05", "B1", "05_plan_to_video/outputs/B1/*.mp4"), ("07", "B1v2", "07_plan_v2/outputs/B1v2/*.mp4")]
    for exp, cond, p in pats:
        for v in sorted(glob.glob(os.path.join(EXP, p))):
            m = RE.search(v)
            if not m or "goal2_" in v or float(m.group(4)) > 0 or float(m.group(5)) <= 0: continue
            sc = m.group(1); S = PH.scene(sc)
            tx, ty = float(m.group(2)) * 832, (1 - float(m.group(3))) * PH.H
            if np.hypot(tx - S["A"][0], ty - S["A"][1]) > 3 * S["r"]: continue          # 目標力不在 A 上（01 arrowB）
            yield exp, cond, sc, int(m.group(7)), float(m.group(6)), float(m.group(5)), v


def cut(S, th):
    return abs(sd(th, PH.ang(S["A"] - S["C"])))


def cbin(c):
    return "ok" if c < 60 else ("thin" if c < 90 else "impossible")


def build_table():
    from verifier import track_multi, judge_tracks, onset
    NS = {}; src = open(os.path.join(EXP, "08_verify_loop", "rescore_all.py")).read().split("\nrows = []")[0]
    exec(compile(src.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {os.path.join(EXP, '08_verify_loop')!r}"), "r", "exec"), NS)
    USER = NS["USER"]; rows = []
    for exp, cond, sc, seed, th, F, v in videos():
        S = PH.scene(sc); r = S["r"]
        cap = json.load(open(v[:-4] + "-text.json"))["text_prompt"]; capA, capB = PH.caption_dirs(cap)
        tr = track_multi(v, [S["C"], S["A"], S["B"]], r); j = judge_tracks(tr, S["thA"], S["thB"], r); pc, pa, pb = tr
        i0 = j["A_contact_frame"] if j["A_contact"] else 0
        cue_after = None
        if j["A_contact"]:
            k = min(i0 + 10, len(pc) - 1); d = pc[k] - pc[i0]
            if np.linalg.norm(d) > 3: cue_after = round(PH.ang(d), 1)
        Pc = S["A"] - 2 * r * (S["A"] - S["C"]) / np.linalg.norm(S["A"] - S["C"])
        toA, tolA = PH.to_B(S, "chain"); toC, tolC = PH.to_B(S, "carom", Pc)
        u = USER.get(os.path.relpath(v, EXP))
        rows.append(dict(exp=exp, cond=cond, scene=sc, kind=S["kind"], seed=seed, goal=th, force=F, capA=capA, capB=capB,
                         cut=round(cut(S, th), 1), cue_first=int(j["cue_first"]), A_contact=int(j["A_contact"]),
                         A_moved=int(j["onset_A"] >= 0 and j["distA"] > 10), dirA=j["dirA"], cue_after=cue_after,
                         toB_A=round(toA, 1), tol_A=round(tolA, 1), toB_C=round(toC, 1), tol_C=round(tolC, 1),
                         seq_ok=int(j["seq_ok"]), score=j["score"], user=u["user_verdict"] if u else "", file=os.path.relpath(v, EXP)))
        print(exp, cond, sc, seed, th, "cueA", rows[-1]["cue_first"], rows[-1]["A_contact"], "dirA", j["dirA"], "seq", j["seq_ok"], rows[-1]["user"], flush=True)
    json.dump(rows, open(os.path.join(HERE, "results", "goal_table.json"), "w"), indent=1, ensure_ascii=False)
    f = lambda x: "—" if x is None else x
    L = ["# 15 目標力（A 上）的資料表（`goal_model.py`）", "", f"- {len(rows)} 支；使用者判成功 {sum(r['user'] == 'success' for r in rows)}。切球角 = 目標方向和 C→A 的差（≥ 90° 物理上推不出來）。", "",
         "| 實驗 | 條件 | 場景 | seed | 目標方向 | 切球角 | capA | 母球先動 | 碰 A | A 實際 | 母球撞 A 後 | 往 B（從 A） | 順序 | 使用者 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['exp']} | {r['cond']} | {r['scene']} | {r['seed']} | {r['goal']} | {r['cut']} | {f(r['capA'])} | {r['cue_first']} | {r['A_contact']} | {f(r['dirA'])} | "
                 f"{f(r['cue_after'])} | {r['toB_A']}±{r['tol_A']} | {r['seq_ok']} | {r['user'] or '—'} |")
    open(os.path.join(HERE, "results", "goal_table.md"), "w").write("\n".join(L) + "\n")
    return rows


# ---------- 規律 ----------
def fit(rows, direct_params):
    P = dict(start={})
    for b in ("ok", "thin", "impossible"):
        rs = [r for r in rows if cbin(r["cut"]) == b]; k = sum(r["cue_first"] and r["A_contact"] for r in rs)
        P["start"][b] = dict(p=(k + 1) / (len(rs) + 2), n=len(rs), k=k)
    fol = [r for r in rows if r["A_contact"] and r["A_moved"] and r["dirA"] is not None]
    e = [sd(r["dirA"], r["goal"]) for r in fol]; inn = [x for x in e if abs(x) <= FOLLOW]
    P["follow"] = dict(p=(len(inn) + 1) / (len(e) + 2), n=len(e), k=len(inn))
    P["sig_g"] = float(np.sqrt((np.sum(np.square(inn)) + N_SIG0 * SIG0 ** 2) / (len(inn) + N_SIG0)))
    P["B_in"], P["B_out"] = direct_params["B_in"], direct_params["B_out"]
    P["C"], P["sig_C"] = direct_params["C"]["aim"], direct_params["sig_C"]          # 母球撞 A 後的方向（開侖用），沿用直接力第 2 步
    return P


def predict(P, sc, th):
    """接力：A 往 θg 走，A 的路徑要碰到 B。開侖：A 往 θg 走，母球撞 A 後偏出去，母球的路徑要碰到 B。
    兩種都和直接力一樣「A 或母球任一顆往 B」都算（使用者的成功定義只看順序）。"""
    S = PH.scene(sc); r = S["r"]
    p0 = P["start"][cbin(cut(S, th))]["p"]
    toA, tolA = PH.bank_target(S) if S["kind"] == "bank" else PH.to_B(S, "chain")
    pA = P["follow"]["p"] * GR.p_within(th, P["sig_g"], toA, tolA) + (1 - P["follow"]["p"]) * 2 * tolA / 360
    pC = 0.0
    if S["kind"] == "carom":
        # 母球撞 A 時的位置：A 往 θg 走 → 母球在 A 的反方向 2r；母球撞 A 後：沿切線（物理）、沿原本方向，或亂走（直接力第 2 步的比例）
        Pc = S["A"] - 2 * r * PH.uvec(th); inc = PH.ang(Pc - S["C"])
        tang = min([(th + 90) % 360, (th - 90) % 360], key=lambda q: abs(sd(q, inc)))
        toC, tolC = PH.to_B(S, "carom", Pc); f = P["C"]["frac"]; sC = P["sig_C"]
        pC = f["tangent"] * GR.p_within(tang, sC, toC, tolC) + f["straight"] * GR.p_within(inc, sC, toC, tolC) + f["other"] * 2 * tolC / 360
    p_in = 1 - (1 - pA) * (1 - pC)
    return float(p0 * (p_in * P["B_in"]["p"] + (1 - p_in) * P["B_out"]["p"]))


def label(r):
    return 1 if r["user"] == "success" else (0 if r["user"] in ("fail", "near_miss") else r["seq_ok"])


def main():
    tj = os.path.join(HERE, "results", "goal_table.json")
    rows = json.load(open(tj)) if (len(sys.argv) > 1 and sys.argv[1] == "--reuse") else build_table()
    DP = json.load(open(os.path.join(HERE, "results", "params_loso.json")))
    PL = {sc: fit([r for r in rows if r["scene"] != sc], DP["loso"][sc]) for sc in PH.SCENES_ORDER}
    PALL = fit(rows, DP["all"])
    y = [label(r) for r in rows]; p = [predict(PL[r["scene"]], r["scene"], r["goal"]) for r in rows]
    L = ["# 15 目標力（A 上）的規律（`goal_model.py`，leave-one-scene-out）", "", f"- 資料 {len(rows)} 支（`goal_table.md`）；使用者判成功 {sum(r['user'] == 'success' for r in rows)}。", "",
         "## 1. 模型會不會讓母球先動、去碰到 A", "", "| 切球角 | 影片 | 母球先動並碰到 A |", "|---|---|---|"]
    for b, name in (("ok", "< 60°"), ("thin", "60–90°"), ("impossible", "≥ 90°（物理上推不出來）")):
        L.append(f"| {name} | {PALL['start'][b]['n']} | {PALL['start'][b]['k']} |")
    L += ["", "## 2. A 照目標方向走嗎", "", f"- 碰到 A 而且 A 有動的 {PALL['follow']['n']} 支：跟著目標方向（≤ 45°）{PALL['follow']['k']} 支；跟著時 σ = {PALL['sig_g']:.1f}°。", "",
          "## 3. 第二段：沿用直接力第 2 步（A 或母球往 B 走 → 順序對）", "",
          "## 檢查：用其他 7 個場景預測這個場景的舊影片", "", f"- AUC = {GR.auc(y, p) if GR.auc(y, p) is None else round(GR.auc(y, p), 2)}（成功 {sum(y)} / {len(y)}）"]
    out = {}
    for sc in PH.SCENES_ORDER:
        g = np.array([predict(PL[sc], sc, a) for a in np.arange(0, 360, 1.0)])
        s = PL[sc]["sig_g"]; k = np.arange(-int(2 * s), int(2 * s) + 1); w = np.exp(-0.5 * (k / s) ** 2) * 0 + 1; w /= w.sum()
        out[sc] = dict(p=g.round(4).tolist())
        i = int(np.argmax(g)); S = PH.scene(sc)
        L.append(f"- {sc}（{'接力' if S['kind'] == 'chain' else '開侖'}，θA {S['thA']:.0f}°）：先驗最高 θg = {i}°（{PH.WORDS[PH.nearest_word(i)]}），P = {g[i]:.2f}；A→B = {PH.ang(S['B'] - S['A']):.0f}°，切球角 {cut(S, i):.0f}°")
    json.dump(dict(angles=list(range(360)), scenes=out, loso=PL, all=PALL), open(os.path.join(HERE, "results", "goal_prior.json"), "w"), indent=1)
    open(os.path.join(HERE, "results", "goal_rules.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
