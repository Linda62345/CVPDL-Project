"""
15 第二種做法的 BO：**目標力加在 A 上**（使用者 12/08：目標力規劃 A 的方向，要去打 B；母球不給力，用 caption 描述）。
和直接力（bo.py）輪流跑：兩個程式各自一次放一支到同一個 queue/，伺服器依檔名順序做（g… 排在 r… 前面），所以自然一支一支交錯。

動作：目標力的角度 θg（A 要往哪走）。力道 400（06：目標力的力道對距離也幾乎沒作用）。
  接力：θg 在 A→B 附近，caption「母球撞 A，A 往 θg 的方向詞走並撞到 B」。
  開侖（使用者 12/09：開侖還是要寫開侖）：θg 在使用者的 θA 附近，caption 照原本：「母球撞 A，A 往 θg 的方向詞走；母球偏出去撞到 B」。
先驗：goal_model.py（只用 01–11 的 30 支目標力影片，leave-one-scene-out）。
GP：整個場景一起偏 0.12 + 角度的局部變化 0.05（長度 10°；0.08 時 Thompson 常抽到 ±30° 邊緣）；觀測雜訊 0.2；Thompson sampling。
候選 = 接力 A→B ±30°、開侖 θA ±30°。試跑時曾選到 40°（pool6b、pool1，A→B 是 177°、353°）：
  舊資料「物理上推不出來」的 5 支母球都有去碰 A（5/5），讓先驗高估了和 B 無關的角度。
每個場景 4 支；第 30 步「分數 < 2.5 而且順序不對」或「A 提早動」就停（check_step30.py）。
12/09：caption v2 多一句「A 在母球撞到之前都不動」；A 提早動的完整影片自動判失敗。
用法：setsid nohup python bo_goal.py > logs/bo_goal.out 2>&1 < /dev/null &      python bo_goal.py --dry
"""
import csv, glob, json, os, re, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import physics as PH  # noqa: E402
import bo as BO  # noqa: E402

ORDER = BO.ORDER; N_PER = 3; FORCE = 400.0; G_SD, L_SD, ELL = 0.12, 0.05, 10.0; NOISE = 0.2; P_MIN = 0.05; WIN = 30.0
TRIALS = os.path.join(BO.RES, "bo_goal_trials.jsonl")
GP = json.load(open(os.path.join(BO.RES, "goal_prior.json")))
ANG = np.arange(0, 360, 1.0)


def load_trials():
    return [json.loads(l) for l in open(TRIALS)] if os.path.exists(TRIALS) else []


def center(sc):
    """目標力的中心方向：接力 = A→B（A 去打 B）；開侖 = 使用者的 θA（A 往 θA，母球再去打 B）。"""
    S = PH.scene(sc)
    return PH.ang(S["B"] - S["A"]) if S["kind"] == "chain" else S["thA"]     # 開侖、bank：使用者的 θA


def choose(sc, trials, labels, rng, mask=None):
    m0 = np.array(GP["scenes"][sc]["p"])
    K = G_SD ** 2 + L_SD ** 2 * BO.kern(ANG, ANG, ELL)
    obs = [t for t in trials if t["scene"] == sc and t["tid"] not in BO.OLD]; mu, C = m0.copy(), K
    if obs:
        xi = np.array([int(round(t["angle"])) % 360 for t in obs]); y = np.array([BO.y_of(t, labels) for t in obs], float)
        A = np.linalg.solve(K[np.ix_(xi, xi)] + NOISE * np.eye(len(xi)), K[:, xi].T)
        mu, C = m0 + A.T @ (y - m0[xi]), K - K[:, xi] @ A
    w, V = np.linalg.eigh(C); s = mu + V @ (np.sqrt(np.clip(w, 0, None)) * rng.standard_normal(len(mu)))
    near = np.array([abs(PH.sdiff(a, center(sc))) <= WIN for a in ANG])     # 接力：A→B ±30°；開侖：θA ±30°
    cand = near & (m0 >= P_MIN) & (True if mask is None else mask); s[~cand] = -np.inf; i = int(np.argmax(s))
    return dict(angle=float(ANG[i]), sample=float(s[i]), post_mean=float(mu[i]), post_sd=float(np.sqrt(max(C[i, i], 0))), prior=float(m0[i]), n_cand=int(cand.sum()))


def caption(sc, th):
    """依場景類型寫（接力 / 開侖 / bank），A = θg 最近的方向詞，B = θB 最近的詞。"""
    return PH.caption_for(sc, PH.nearest_word(th), PH.nearest_word(PH.scene(sc)["thB"]), wait=True)   # v2：A 等母球撞到才動


def write_csv(path, sc, th, cap):
    S = PH.scene(sc)
    row = dict(image=f"{sc}.png", projectile_force_angle=-1, projectile_force_magnitude=-1, projectile_coordx=int(S["C"][0]),
               projectile_coordy=int(PH.H - S["C"][1]), projectile_mass=-1, target_indirect_force_angle=th, target_indirect_force_magnitude=FORCE,
               target_coordx=int(S["A"][0]), target_coordy=int(PH.H - S["A"][1]), target_mass=-1, width=832, height=PH.H, caption=cap,
               target_start_frame=0)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=BO.FIELDS); w.writeheader(); w.writerow(row)


def judge_final(sc, video):
    sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
    from verifier import judge
    S = PH.scene(sc)
    try:
        return judge(video, S["C"].tolist(), S["A"].tolist(), S["B"].tolist(), S["thA"], S["thB"], S["r"])
    except Exception as e:
        print("[judge] error", e, flush=True); return None


def run_one(k, sc, trials, labels):
    import shutil
    tid = BO.tid_for("g", k, sc); seed = 2000 + len(trials); ch = choose(sc, trials, labels, np.random.default_rng(seed))
    cap = caption(sc, ch["angle"])
    img = os.path.join(BO.CSVD, "images", f"{sc}.png")
    if not os.path.exists(img): shutil.copy(os.path.join(EXP, "11_wm_plan", "data", "images", f"{sc}.png"), img)
    cpath = os.path.join(BO.CSVD, f"{tid}.csv"); write_csv(cpath, sc, ch["angle"], cap)
    out = os.path.join(HERE, "outputs_goal", sc, tid); os.makedirs(out, exist_ok=True)
    job = dict(csv=cpath, seed=seed, output_dir=out, preview_steps=[30], mode="check",
               check_cmd=f"{BO.PY} {os.path.join(HERE, 'check_step30.py')} {{preview}} {sc}")
    qn = BO.qname(k, sc, tid); jf = os.path.join(BO.Q, qn)
    if not (os.path.exists(jf) or os.path.exists(os.path.join(BO.Q, tid + ".json")) or BO.is_done(tid, qn)):   # 重新啟動時不要重送
        json.dump(job, open(jf + ".tmp", "w"), indent=1); os.replace(jf + ".tmp", jf)
    print(time.strftime("[%H:%M:%S]"), tid, "goal angle", ch["angle"], f"prior {ch['prior']:.2f} post {ch['post_mean']:.2f}±{ch['post_sd']:.2f}", "seed", seed, flush=True)
    t0 = time.time()
    while not BO.is_done(tid, qn):
        if os.path.exists(os.path.join(BO.Q, "STOP")): return None
        time.sleep(15)
    finals = [v for v in glob.glob(os.path.join(out, "*.mp4")) if re.search(r"__seed_\d+\.mp4$", v)]
    prev = glob.glob(os.path.join(out, "*-preview_step30.mp4.score.json")); s30 = json.load(open(prev[0])) if prev else None
    y = 0
    if finals:
        r = judge_final(sc, finals[0]); y = int(r["seq_ok"]) if r else 0
        try:
            e = PH.early_A(finals[0], PH.scene(sc))[0]
            if e: y = 0          # A 提早動 → 自動判失敗（使用者可以在 user_labels.json 改）
        except Exception as ex:
            print("[early] error", ex, flush=True)
    t = dict(tid=tid, scene=sc, round=k, seed=seed, angle=ch["angle"], caption=cap, choice=ch, score30=None if s30 is None else s30["score"],
             seq30=None if s30 is None else s30["seq_ok"], full=bool(finals), y_auto=y, video=os.path.relpath(finals[0], EXP) if finals else None,
             sec=round(time.time() - t0))
    open(TRIALS, "a").write(json.dumps(t, ensure_ascii=False) + "\n")
    print(time.strftime("[%H:%M:%S]"), tid, "score30", t["score30"], "full", t["full"], "y_auto", y, flush=True)
    return t


def main():
    print(time.strftime("[%H:%M:%S]"), "BO goal-force start", N_PER, "per scene", flush=True)
    for k in range(1, N_PER + 1):
        for sc in ORDER:
            trials = load_trials()
            tid = BO.tid_for("g", k, sc)
            if any(t["tid"] == tid for t in trials): continue
            labels = json.load(open(BO.LABELS)) if os.path.exists(BO.LABELS) else {}
            if run_one(k, sc, trials, labels) is None:
                print("STOP", flush=True); return
    print(time.strftime("[%H:%M:%S]"), "ALL DONE", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dry":
        for sc in ORDER:
            ch = choose(sc, [], {}, np.random.default_rng(2000)); print(sc, ch); print("   ", caption(sc, ch["angle"]))
    else:
        main()
