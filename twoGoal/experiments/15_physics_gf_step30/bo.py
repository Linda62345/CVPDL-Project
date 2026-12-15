"""
15 第 4 步：Bayesian optimization（Thompson sampling）。每個場景 4 支，8 個場景輪流（每輪每個場景 1 支）。

每個場景：動作 = 推的角度（1°）× caption 的 A 方向詞（8 個）；caption 的 B 方向詞 = 使用者 θB 最近的詞；力道 400。
模型：一個 Gaussian process，描述「(角度, 方向詞) → 成功機率」：
  - 平均 = 第 3 步的先驗（只用其他場景的規律；其他場景跑出新影片後會重估）；
  - 先驗可能錯的地方分三層（共變異相加）：
      整個場景一起偏 G_SD = 0.12（例如舊影片裡 pool4 先驗 0.44 但 0/9：失敗會把整個場景往下拉）；
      每個方向詞各自偏 W_SD = 0.06（同一個詞的所有角度一起動）；
      角度的局部變化 L_SD = 0.06，高斯核，長度 = σ_cue（7°；推的角度差不到這麼多，Goal Force 看起來就一樣）；
  - 觀測雜訊 = 0.2（同一個設定換 seed 結果會不同）。
選下一支：從後驗抽一個樣本，挑最高的動作。候選 = 先驗 ≥ 這個場景最高先驗的一半（第 3 步的「可以試的範圍」，3–14%）；
  每格各自的隨機性不能太大，不然「抽出來最高」只是雜訊（CPU 試跑時曾選到先驗 0.06 的動作）。
共用規律的更新：新影片也加進第 2 步的資料表，其他場景的先驗用「01–11 + 新影片（不含自己）」重估。
用法：先 gpu_server.sh，再 setsid nohup python bo.py > logs/bo.out 2>&1 < /dev/null &
      python bo.py --dry  只印出每個場景第一支會選什麼（不送工作）
"""
import csv, glob, json, os, re, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import physics as PH  # noqa: E402
import gf_rules as GR  # noqa: E402
import prior as PR  # noqa: E402

ORDER = ["pool5", "pool6b", "pool7", "pool8", "pool2", "pool4", "pool1", "pool3"]
N_PER = 3; FORCE = 400.0; G_SD, W_SD, L_SD = 0.12, 0.06, 0.06; NOISE = 0.2; P_MIN = 0.05
Q = os.path.join(HERE, "queue"); RES = os.path.join(HERE, "results"); CSVD = os.path.join(HERE, "data", "csv")
TRIALS = os.path.join(RES, "bo_trials.jsonl")
# 舊設計跑的（12/09 使用者更正 pool5 = 開侖之前，用接力的 caption）：保留紀錄，但不當 BO 的觀測，並補跑一支
# 12/09 caption v2（A 等母球撞到才動）：g1_pool5x 是舊 caption，也不當觀測
OLD = {"r1_pool5", "g1_pool5", "g1_pool5x"}; LABELS = os.path.join(RES, "user_labels.json")
PY = os.path.abspath(os.path.join(EXP, "..", "..", "goal-force", "venv", "bin", "python"))
ANG, WORDS = PR.ANG, PR.WORDS
PRIOR0 = json.load(open(os.path.join(RES, "prior.json")))["scenes"]
FIELDS = ["image", "projectile_force_angle", "projectile_force_magnitude", "projectile_coordx", "projectile_coordy",
          "projectile_mass", "target_indirect_force_angle", "target_indirect_force_magnitude", "target_coordx",
          "target_coordy", "target_mass", "width", "height", "caption", "target_start_frame"]


# ---------- 資料 ----------
def qname(k, sc, tid):
    """佇列檔名：輪 _ 場景順序 _ 編號。伺服器照檔名做 → 先照輪、再照場景，三種做法才會真的輪流
    （12/09 以前只用編號，b… g… 永遠排在 r… 前面，直接力從 01:20 卡到 09:30）。"""
    return f"{k}_{ORDER.index(sc)}_{tid}.json"


def is_done(tid, qn):
    return any(os.path.exists(os.path.join(Q, "done", n)) for n in (qn, tid + ".json"))


def tid_for(prefix, k, sc):
    """這一支的編號：舊設計用過的編號加 x、y… 往下排。"""
    base = f"{prefix}{k}_{sc}"
    for suf in ["", "x", "y", "z"]:
        if base + suf not in OLD: return base + suf


def load_trials():
    return [json.loads(l) for l in open(TRIALS)] if os.path.exists(TRIALS) else []


def y_of(t, labels):
    return labels.get(t["tid"], t["y_auto"])


def prior_mean(sc, trials):
    """先驗平均：規律用 01–11 + 其他場景的新影片（不含這個場景）重估。"""
    rows = [r for r in GR.ROWS if r["scene"] != sc] + [t["row"] for t in trials if t["scene"] != sc and t.get("row")]
    if len(rows) == len([r for r in GR.ROWS if r["scene"] != sc]):
        return np.array(PRIOR0[sc]["p"])
    return PR.grid(GR.fit(rows), sc)


# ---------- GP ----------
def kern(a, b, ell):
    d = np.abs((a[:, None] - b[None] + 180) % 360 - 180)
    return np.exp(-0.5 * (d / ell) ** 2)


def posterior(sc, trials, labels):
    """回傳 先驗 m0 (360, 8)、候選遮罩、後驗平均 (2880,)、後驗共變異 (2880, 2880)；格子順序 = 方向詞 j × 角度 i。"""
    m0 = prior_mean(sc, trials)
    ell = GR.fit([r for r in GR.ROWS if r["scene"] != sc])["sig_cue"]
    n, nw = len(ANG), len(WORDS)
    R = kern(ANG, ANG, ell)
    K = np.full((nw * n, nw * n), G_SD ** 2)
    for j in range(nw):
        K[j * n:(j + 1) * n, j * n:(j + 1) * n] += W_SD ** 2 + L_SD ** 2 * R
    mu0 = m0.T.ravel()
    obs = [t for t in trials if t["scene"] == sc and t["tid"] not in OLD]
    cand = m0 >= max(P_MIN, 0.5 * m0.max())
    if not obs: return m0, cand, mu0, K
    xi = np.array([WORDS.index(t["word"]) * n + int(round(t["angle"])) % 360 for t in obs])
    y = np.array([y_of(t, labels) for t in obs], float)
    Kxx = K[np.ix_(xi, xi)] + NOISE * np.eye(len(xi)); Kgx = K[:, xi]
    A = np.linalg.solve(Kxx, Kgx.T)
    return m0, cand, mu0 + A.T @ (y - mu0[xi]), K - Kgx @ A


def choose(sc, trials, labels, rng):
    m0, cand, mu, C = posterior(sc, trials, labels)
    n = len(ANG)
    w_, V = np.linalg.eigh(C); s = mu + V @ (np.sqrt(np.clip(w_, 0, None)) * rng.standard_normal(len(mu)))
    s[~cand.T.ravel()] = -np.inf
    k = int(np.argmax(s)); j, i = divmod(k, n)
    return dict(angle=float(ANG[i]), word=int(WORDS[j]), sample=float(s[k]), post_mean=float(mu[k]), post_sd=float(np.sqrt(max(C[k, k], 0))),
                prior=float(m0[i, j]), n_cand=int(cand.sum()))


# ---------- Goal Force 的輸入 ----------
def caption(sc, wA, wB):
    return PH.caption_for(sc, wA, wB)      # 依場景類型（接力 / 開侖 / bank）寫，使用者 12/09 更正 pool5、pool3


def write_csv(path, sc, angle, cap):
    S = PH.scene(sc)
    row = dict(image=f"{sc}.png", projectile_force_angle=angle, projectile_force_magnitude=FORCE, projectile_coordx=int(S["C"][0]),
               projectile_coordy=int(PH.H - S["C"][1]), projectile_mass=-1, target_indirect_force_angle=-1, target_indirect_force_magnitude=-1,
               target_coordx=int(S["A"][0]), target_coordy=int(PH.H - S["A"][1]), target_mass=-1, width=832, height=PH.H, caption=cap,
               target_start_frame=0)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerow(row)


# ---------- 主迴圈 ----------
def run_one(k, sc, trials, labels):
    import shutil
    tid = tid_for("r", k, sc); seed = 1000 + len(trials)
    rng = np.random.default_rng(seed)
    ch = choose(sc, trials, labels, rng); wB = PH.nearest_word(PH.scene(sc)["thB"])
    cap = caption(sc, ch["word"], wB)
    img = os.path.join(CSVD, "images", f"{sc}.png")
    if not os.path.exists(img): shutil.copy(os.path.join(EXP, "11_wm_plan", "data", "images", f"{sc}.png"), img)
    cpath = os.path.join(CSVD, f"{tid}.csv"); write_csv(cpath, sc, ch["angle"], cap)
    out = os.path.join(HERE, "outputs", sc, tid); os.makedirs(out, exist_ok=True)
    job = dict(csv=cpath, seed=seed, output_dir=out, preview_steps=[30], mode="check",
               check_cmd=f"{PY} {os.path.join(HERE, 'check_step30.py')} {{preview}} {sc}")
    qn = qname(k, sc, tid); jf = os.path.join(Q, qn)
    if not (os.path.exists(jf) or os.path.exists(os.path.join(Q, tid + ".json")) or is_done(tid, qn)):   # 重新啟動時不要重送
        json.dump(job, open(jf + ".tmp", "w"), indent=1); os.replace(jf + ".tmp", jf)
    print(time.strftime("[%H:%M:%S]"), tid, "angle", ch["angle"], "capA", PH.WORDS[ch["word"]], f"prior {ch['prior']:.2f} post {ch['post_mean']:.2f}±{ch['post_sd']:.2f}",
          "seed", seed, flush=True)
    t0 = time.time()
    while not is_done(tid, qn):
        if os.path.exists(os.path.join(Q, "STOP")): return None
        time.sleep(15)
    finals = [v for v in glob.glob(os.path.join(out, "*.mp4")) if re.search(r"__seed_\d+\.mp4$", v)]
    prev = glob.glob(os.path.join(out, "*-preview_step30.mp4.score.json"))
    s30 = json.load(open(prev[0])) if prev else None
    row = None
    if finals:
        row = GR_row(sc, finals[0])
        y = int(row["seq_ok"]) if row else 0
    else:
        y = 0
        pv = glob.glob(os.path.join(out, "*-preview_step30.mp4"))
        if pv: row = GR_row(sc, pv[0])
    t = dict(tid=tid, scene=sc, round=k, seed=seed, angle=ch["angle"], word=ch["word"], caption=cap, choice=ch,
             score30=None if s30 is None else s30["score"], seq30=None if s30 is None else s30["seq_ok"], full=bool(finals),
             y_auto=y, video=os.path.relpath(finals[0], EXP) if finals else None, sec=round(time.time() - t0), row=row)
    open(TRIALS, "a").write(json.dumps(t, ensure_ascii=False) + "\n")
    print(time.strftime("[%H:%M:%S]"), tid, "score30", t["score30"], "full", t["full"], "y_auto", y, flush=True)
    return t


def GR_row(sc, video):
    """新影片 → 第 1 步資料表的一列（追蹤），給共用規律更新用。"""
    try:
        import gf_table as GT
        m = re.search(r"seed_(\d+)", video)
        r = GT.row_for("15", "bo", sc, int(m.group(1)), video)
        if r: r.pop("caption", None)
        return r
    except Exception as e:
        print("[row] error", e, flush=True); return None


def main():
    for d in (Q, os.path.join(Q, "done"), os.path.join(CSVD, "images"), RES): os.makedirs(d, exist_ok=True)
    print(time.strftime("[%H:%M:%S]"), "BO start", N_PER, "per scene", flush=True)
    for k in range(1, N_PER + 1):
        for sc in ORDER:
            trials = load_trials()
            tid = tid_for("r", k, sc)
            if any(t["tid"] == tid for t in trials): continue
            labels = json.load(open(LABELS)) if os.path.exists(LABELS) else {}
            if run_one(k, sc, trials, labels) is None:
                print("STOP", flush=True); return
    print(time.strftime("[%H:%M:%S]"), "ALL DONE", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dry":
        tr = load_trials()
        for sc in ORDER:
            ch = choose(sc, tr, {}, np.random.default_rng(1000))
            print(sc, ch, "\n   ", caption(sc, ch["word"], PH.nearest_word(PH.scene(sc)["thB"])))
    else:
        main()
