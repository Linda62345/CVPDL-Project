"""
15 第三種做法（12/09 使用者：目標力的 A 常在母球撞到前就自己動 → 兩種力一起給）：
  - 目標力加在 A 上，角度 θg（和 bo_goal.py 一樣：接力 A→B ±30°，開侖、撞邊 θA ±30°）；
  - 直接力推母球，角度用**物理算**：要讓 A 往 θg 走，母球撞 A 時要在 Pc = A − 2r·u(θg)，推的角度 = C→Pc 的方向。
    所以只有 θg 一個變數；切球角 ≥ 80° 的 θg 推不出來，不當候選。整個 ±30° 都推不出來（pool8）→ 母球直接瞄 A 中心。
  - caption v2（A 等母球撞到才動），力道兩個都 400。
BO：和 bo_goal.py 同一個 GP（先驗 = 目標力的先驗；兩種力一起給的舊資料 = 0 支），自己的觀測。
第 30 步：分數 < 2.5 而且順序不對，或 A 提早動 → 停。完整影片 A 提早動 → 自動判失敗。
編號 b<輪>_<場景>，種子 3000 起，影片 outputs_both/，紀錄 results/bo_both_trials.jsonl、logs/bo_both.out。
三種做法輪流：伺服器依檔名做，b… < g… < r…，每個程式一次只放一支，所以每輪三種各一支。
用法：setsid nohup python bo_both.py > logs/bo_both.out 2>&1 < /dev/null &      python bo_both.py --dry
"""
import csv, glob, json, os, re, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import physics as PH  # noqa: E402
import bo as BO  # noqa: E402
import bo_goal as BG  # noqa: E402

ORDER = BO.ORDER; N_PER = 3; FORCE = 400.0; MAX_CUT = 80.0
TRIALS = os.path.join(BO.RES, "bo_both_trials.jsonl")


def load_trials():
    return [json.loads(l) for l in open(TRIALS)] if os.path.exists(TRIALS) else []


def cue_angle(S, th):
    """讓 A 往 θg 走的推桿角度和切球角。整個 ±30° 都推不出來的場景（pool8：A→B 要切 114°）→ 直接瞄 A 的中心，方向交給目標力。"""
    if not feasible_any(S["name"]):
        return PH.ang(S["A"] - S["C"]), abs(PH.sdiff(PH.ang(S["A"] - S["C"]), th))
    Pc = S["A"] - 2 * S["r"] * PH.uvec(th); phi = PH.ang(Pc - S["C"])
    return phi, abs(PH.sdiff(phi, th))


def _cut(S, a):
    Pc = S["A"] - 2 * S["r"] * PH.uvec(a); return abs(PH.sdiff(PH.ang(Pc - S["C"]), a))


def feasible(sc):
    S = PH.scene(sc); near = np.array([abs(PH.sdiff(a, BG.center(sc))) <= BG.WIN for a in BG.ANG])
    f = np.array([_cut(S, a) < MAX_CUT for a in BG.ANG])
    return f if (f & near).any() else None


def feasible_any(sc):
    return feasible(sc) is not None


def write_csv(path, sc, phi, th, cap):
    S = PH.scene(sc)
    row = dict(image=f"{sc}.png", projectile_force_angle=round(phi, 1), projectile_force_magnitude=FORCE, projectile_coordx=int(S["C"][0]),
               projectile_coordy=int(PH.H - S["C"][1]), projectile_mass=-1, target_indirect_force_angle=th, target_indirect_force_magnitude=FORCE,
               target_coordx=int(S["A"][0]), target_coordy=int(PH.H - S["A"][1]), target_mass=-1, width=832, height=PH.H, caption=cap,
               target_start_frame=0)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=BO.FIELDS); w.writeheader(); w.writerow(row)


def run_one(k, sc, trials, labels):
    import shutil
    tid = BO.tid_for("b", k, sc); seed = 3000 + len(trials); S = PH.scene(sc)
    ch = BG.choose(sc, trials, labels, np.random.default_rng(seed), mask=feasible(sc))
    th = ch["angle"]; phi, cut = cue_angle(S, th); cap = BG.caption(sc, th)
    img = os.path.join(BO.CSVD, "images", f"{sc}.png")
    if not os.path.exists(img): shutil.copy(os.path.join(EXP, "11_wm_plan", "data", "images", f"{sc}.png"), img)
    cpath = os.path.join(BO.CSVD, f"{tid}.csv"); write_csv(cpath, sc, phi, th, cap)
    out = os.path.join(HERE, "outputs_both", sc, tid); os.makedirs(out, exist_ok=True)
    job = dict(csv=cpath, seed=seed, output_dir=out, preview_steps=[30], mode="check",
               check_cmd=f"{BO.PY} {os.path.join(HERE, 'check_step30.py')} {{preview}} {sc}")
    qn = BO.qname(k, sc, tid); jf = os.path.join(BO.Q, qn)
    if not (os.path.exists(jf) or os.path.exists(os.path.join(BO.Q, tid + ".json")) or BO.is_done(tid, qn)):
        json.dump(job, open(jf + ".tmp", "w"), indent=1); os.replace(jf + ".tmp", jf)
    print(time.strftime("[%H:%M:%S]"), tid, "goal", th, "cue", round(phi, 1), "cut", round(cut, 1),
          f"prior {ch['prior']:.2f} post {ch['post_mean']:.2f}±{ch['post_sd']:.2f}", "seed", seed, flush=True)
    t0 = time.time()
    while not BO.is_done(tid, qn):
        if os.path.exists(os.path.join(BO.Q, "STOP")): return None
        time.sleep(15)
    finals = [v for v in glob.glob(os.path.join(out, "*.mp4")) if re.search(r"__seed_\d+\.mp4$", v)]
    prev = glob.glob(os.path.join(out, "*-preview_step30.mp4.score.json")); s30 = json.load(open(prev[0])) if prev else None
    y, early = 0, None
    if finals:
        r = BG.judge_final(sc, finals[0]); y = int(r["seq_ok"]) if r else 0
        try:
            early = PH.early_A(finals[0], S)[0]
            if early: y = 0
        except Exception as ex:
            print("[early] error", ex, flush=True)
    t = dict(tid=tid, scene=sc, round=k, seed=seed, angle=th, cue_angle=phi, cut=cut, caption=cap, choice=ch,
             score30=None if s30 is None else s30.get("score"), early30=None if s30 is None else s30.get("early_A"),
             full=bool(finals), early=early, y_auto=y, video=os.path.relpath(finals[0], EXP) if finals else None, sec=round(time.time() - t0))
    open(TRIALS, "a").write(json.dumps(t, ensure_ascii=False) + "\n")
    print(time.strftime("[%H:%M:%S]"), tid, "score30", t["score30"], "early30", t["early30"], "full", t["full"], "y_auto", y, flush=True)
    return t


def main():
    print(time.strftime("[%H:%M:%S]"), "BO both-forces start", N_PER, "per scene", flush=True)
    for k in range(1, N_PER + 1):
        for sc in ORDER:
            trials = load_trials()
            if any(t["tid"] == BO.tid_for("b", k, sc) for t in trials): continue
            labels = json.load(open(BO.LABELS)) if os.path.exists(BO.LABELS) else {}
            if run_one(k, sc, trials, labels) is None:
                print("STOP", flush=True); return
    print(time.strftime("[%H:%M:%S]"), "ALL DONE", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dry":
        for sc in ORDER:
            S = PH.scene(sc); f = feasible(sc)
            ch = BG.choose(sc, [], {}, np.random.default_rng(3000), mask=f); phi, cut = cue_angle(S, ch["angle"])
            print(sc, S["kind"], "goal", ch["angle"], "cue", round(phi, 1), "cut", round(cut, 1), "n_cand", ch["n_cand"], "prior", round(ch["prior"], 2))
    else:
        main()
