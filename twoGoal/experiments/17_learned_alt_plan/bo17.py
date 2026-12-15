"""
17 第 3 步：目標力方向 θ × prompt，邊跑邊學（使用者 12/11：專注在規劃目標力和 prompt；P1–P4；每個場景 4 支）。

每支影片決定：目標力加在 A 的方向 θ、prompt（P1–P4）。8 個場景輪流，每輪每個場景 1 支，共 4 輪 32 支。
起點（plan17）：10 + 09 + 量到的雜訊 → 每個 θ 的「順序成功機率」P(θ)。
θ 的候選：plan17 的物理候選 A 方向 ±30°（每 1°）；pool8、pool1（做不到）不限制。
prompt：底稿是 15 依類型的寫法（physics.caption_for），A、B 方向詞跟著規劃的方向：
  P1 = caption v2（A 等母球撞到才動）；P2 = P1 ＋ 球桿用力推、母球馬上滾；P3 = P1 ＋ B 等撞它的球到才動；P4 = 沒有等待句（對照）。

邊跑邊學（只用追蹤和自動驗證器；使用者的標記只拿來評估）：
  1. 方向：σ 用其他場景的影片（舊的 + 17 新跑的）重估；這個場景的偏差 b 只用這個場景 17 的影片，貝氏收縮
     b = Σ誤差 / (n + σ²/τ²)，τ = 15°（一支影片只移約 12%）。下一支的目標力 = θ − b；P(θ) 用「b + σ」重算。
  2. 成功：Gaussian process + Thompson sampling（同 15 的 bo.py）。
     先驗平均 m(θ, p) = P(θ) + δp；δp = prompt p 在**其他場景**的「自動成功 − P」平均（收縮：÷(n + 4)），跨場景共用、LOSO。
     核 = 整個場景 0.12² + 同一個 prompt 0.06² + 同一個 prompt 裡角度相近 0.06²·RBF(10°)；觀測雜訊 0.2。
     觀測 y = 自動驗證器的順序成功（A / B 提早動、第 30 步被停 = 0）。
     只從 m ≥ 最高的一半裡選；分數 = 抽樣 − 0.1 × max(A 誤差, B 誤差) / 180（09：同樣好時選離使用者箭頭近的）。
第 30 步停止（check17.py）：15 的規則（分數 < 2.5 且順序不對）、A 提早動（4r）、B 提早動（8r）。
用法：python bo17.py --dry（只印第一輪會選什麼）；setsid nohup python bo17.py > logs/bo17.out 2>&1 < /dev/null &   停止：touch queue/STOP
"""
import csv, glob, json, os, re, shutil, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import plan17 as P  # noqa: E402
import noise17 as NZ  # noqa: E402
import seg  # noqa: E402
sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
import physics as PH  # noqa: E402

N_PER = 4; FORCE = 400.0; TAU = 15.0; WIN = 30.0; PEN = 0.1; K_PROMPT = 4.0
G_SD, W_SD, L_SD, ELL, NOISE_Y = 0.12, 0.06, 0.06, 10.0, 0.2
PROMPTS = ["P1", "P2", "P3", "P4"]
Q = os.path.join(HERE, "queue"); RES = os.path.join(HERE, "results"); CSVD = os.path.join(HERE, "data", "csv")
TRIALS = os.path.join(RES, "bo17_trials.jsonl"); DIRS = os.path.join(RES, "bo17_dirs.jsonl")
PY = os.path.abspath(os.path.join(EXP, "..", "..", "goal-force", "venv", "bin", "python"))
OLD = [r for r in json.load(open(os.path.join(RES, "noise17.json")))["rows"] if r["kind"] == "goal"]
FIELDS = ["image", "projectile_force_angle", "projectile_force_magnitude", "projectile_coordx", "projectile_coordy",
          "projectile_mass", "target_indirect_force_angle", "target_indirect_force_magnitude", "target_coordx",
          "target_coordy", "target_mass", "width", "height", "caption", "target_start_frame"]


def log(*a):
    print(time.strftime("[%m-%d %H:%M:%S]"), *a, flush=True)


def jl(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


# ---------------- prompt ----------------
def prompt(sc, p, thA, thB):
    S = seg.scene(sc); cue, a, b, _, _ = seg.names(sc)
    wA, wB = PH.nearest_word(thA), PH.nearest_word(thB if thB is not None else S["thB"])
    if p == "P4": return PH.caption_for(sc, wA, wB, wait=False)
    cap = PH.caption_for(sc, wA, wB, wait=True)
    if p == "P2":
        i = cap.index(f"The {cue} rolls toward the {a}")
        cap = cap[:i] + f"The cue stick pushes the {cue} hard, and the {cue} starts rolling right away. " + cap[i:]
    if p == "P3":
        hitter = a if S["kind"] in ("chain", "bank") else cue
        i = cap.rindex("The camera is static.")
        extra = f"The {b} stays still until the {hitter} reaches it. "
        j = cap.find("The cue stick lying on the table")          # pool6b：放在結尾的描述句之前
        i = j if 0 <= j < i else i
        cap = cap[:i] + extra + cap[i:]
    return cap


# ---------------- 1. 方向 ----------------
def noise_for(sc):
    new = jl(DIRS)
    others = [r["err"] for r in OLD + new if r["scene"] != sc]
    sd = NZ.robust_sd(others) or 40.0
    own = [r["err"] for r in new if r["scene"] == sc]; n = len(own)
    pv = 1.0 / (n / sd ** 2 + 1.0 / TAU ** 2)
    b = float(sum(own) / (n + sd ** 2 / TAU ** 2)) if n else 0.0
    return dict(sd=round(sd, 1), bias=round(b, 1), sd_eff=round(float(np.sqrt(sd ** 2 + pv)), 1), n_own=n)


# ---------------- 候選 ----------------
_C = {}


def thetas(sc):
    if sc in _C: return _C[sc]
    S, base, meta = P.make_cands(sc)
    phys = base if meta["fallback"] else [c for c in base if c.get("physical", True)]
    out = []
    for th in np.arange(0.0, 360.0):
        near = [c for c in phys if abs(seg.sdiff(th, c["thA"])) <= WIN] if not meta["fallback"] else phys
        if not near: continue
        side = min(near, key=lambda c: abs(seg.sdiff(th, c["thA"])))["side"]
        thB = P.thB_geo(S, float(th), side)
        out.append(dict(th=float(th), side=float(side), thB=thB, errA=abs(seg.sdiff(th, S["thA"])),
                        errB=180.0 if thB is None else abs(seg.sdiff(thB, S["thB"]))))
    _C[sc] = (S, out, meta); return _C[sc]


def p_phys(S, cs, nz):
    return np.array([P.p_goal(S, c["th"], c["side"], nz["sd_eff"], nz["bias"]) for c in cs])


# ---------------- 2. 成功（GP + Thompson） ----------------
def prompt_offsets(sc, trials):
    """δp：prompt p 在其他場景的（自動成功 − 先驗）平均，收縮。"""
    out = {}
    for p in PROMPTS:
        r = [t["y"] - t["choice"]["p_phys"] for t in trials if t["scene"] != sc and t["prompt"] == p]
        out[p] = float(sum(r) / (len(r) + K_PROMPT)) if r else 0.0
    return out


def kern(xa, pa, xb, pb):
    d = np.abs((xa[:, None] - xb[None] + 180) % 360 - 180); same = (pa[:, None] == pb[None]).astype(float)
    return G_SD ** 2 + W_SD ** 2 * same + L_SD ** 2 * same * np.exp(-0.5 * (d / ELL) ** 2)


def choose(sc, trials, rng):
    S, cs, meta = thetas(sc); nz = noise_for(sc); dp = prompt_offsets(sc, trials)
    pp = p_phys(S, cs, nz)
    X = np.array([c["th"] for c in cs for _ in PROMPTS]); Pp = np.array([p for _ in cs for p in PROMPTS])
    base = np.repeat(pp, len(PROMPTS)); m0 = np.clip(base + np.array([dp[p] for p in Pp]), 0, 1)
    dist = np.repeat([max(c["errA"], c["errB"]) for c in cs], len(PROMPTS))
    obs = [t for t in trials if t["scene"] == sc]
    mu, C = m0.copy(), kern(X, Pp, X, Pp)
    if obs:
        xo = np.array([t["th"] for t in obs]); po = np.array([t["prompt"] for t in obs]); y = np.array([t["y"] for t in obs], float)
        idx = [int(np.argmin(np.abs(((X - x + 180) % 360 - 180)) + 1e3 * (Pp != p))) for x, p in zip(xo, po)]
        mo = m0[idx]
        Koo = kern(xo, po, xo, po) + NOISE_Y * np.eye(len(xo)); Kxo = kern(X, Pp, xo, po)
        A = np.linalg.solve(Koo, Kxo.T); mu = m0 + A.T @ (y - mo); C = C - Kxo @ A
    w, V = np.linalg.eigh(C); smp = mu + V @ (np.sqrt(np.clip(w, 0, None)) * rng.standard_normal(len(mu)))
    pool = m0 >= 0.5 * m0.max() if m0.max() > 0 else np.ones(len(m0), bool)
    i = int(np.argmax(np.where(pool, smp - PEN * dist / 180, -np.inf)))
    c = dict(cs[i // len(PROMPTS)]); p = Pp[i]
    c.update(prompt=str(p), p_phys=round(float(base[i]), 3), prior=round(float(m0[i]), 3), post=round(float(mu[i]), 3),
             post_sd=round(float(np.sqrt(max(C[i, i], 0))), 3), sample=round(float(smp[i]), 3), n_pool=int(pool.sum()),
             prompt_offsets={k: round(v, 3) for k, v in dp.items()}, noise=nz, fallback=meta["fallback"])
    c["cmd"] = round((c["th"] - nz["bias"]) % 360, 1)
    c["caption"] = prompt(sc, p, c["th"], c["thB"])
    return c


# ---------------- 生成 ----------------
def write_csv(path, sc, c):
    S = seg.scene(sc)
    row = dict(image=f"{sc}.png", projectile_force_angle=-1, projectile_force_magnitude=-1, projectile_coordx=int(S["C"][0]),
               projectile_coordy=int(seg.H - S["C"][1]), projectile_mass=-1, target_indirect_force_angle=c["cmd"],
               target_indirect_force_magnitude=FORCE, target_coordx=int(S["A"][0]), target_coordy=int(seg.H - S["A"][1]),
               target_mass=-1, width=seg.W, height=seg.H, caption=c["caption"], target_start_frame=0)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerow(row)


def judge(sc, video):
    from verifier import judge as J
    import analyze  # 16 的 B 提早動
    S = seg.scene(sc); r = S["r"]; out = {}
    try:
        j = J(video, S["C"].tolist(), S["A"].tolist(), S["B"].tolist(), S["thA"], S["thB"], r); out["seq_ok"] = bool(j["seq_ok"])
        pc, pa, pb = seg.track(video, [S["C"], S["A"], S["B"]], r)
        e, d, oc, oa = seg.early(pc, pa, r); out.update(early_A=bool(e), early_A_d=d, onset_cue=oc, onset_A=oa)
        bd, be, jj, db = analyze.b_done(pb, [pc, pa], r); out.update(early_B=bool(be), B_hit_d=db)
    except Exception as ex:
        out.update(error=str(ex), seq_ok=False)
    out["y"] = int(out.get("seq_ok", False) and not out.get("early_A") and not out.get("early_B"))
    return out


def run_one(k, sc, trials):
    n = len(trials) + 1; c = choose(sc, trials, np.random.default_rng(1700 + n))
    tid = f"g{k}_{sc}"; seed = 17000 + n
    os.makedirs(os.path.join(CSVD, "images"), exist_ok=True)
    img = os.path.join(CSVD, "images", f"{sc}.png")
    if not os.path.exists(img): shutil.copy(os.path.join(EXP, "11_wm_plan", "data", "images", f"{sc}.png"), img)
    cpath = os.path.join(CSVD, f"{tid}.csv"); write_csv(cpath, sc, c)
    out = os.path.join(HERE, "outputs", sc, tid); os.makedirs(out, exist_ok=True)
    job = dict(csv=cpath, seed=seed, output_dir=out, preview_steps=[30], mode="check",
               check_cmd=f"{PY} {os.path.join(HERE, 'check17.py')} {{preview}} {sc}")
    qn = f"{n:03d}_{tid}.json"; jf = os.path.join(Q, qn)
    if not os.path.exists(os.path.join(Q, "done", qn)):
        json.dump(job, open(jf + ".tmp", "w"), indent=1); os.replace(jf + ".tmp", jf)
    log(tid, f"θ {c['th']:.0f} cmd {c['cmd']} {c['prompt']} B {c['thB']} P {c['p_phys']} prior {c['prior']} post {c['post']}±{c['post_sd']}",
        f"bias {c['noise']['bias']} δp {c['prompt_offsets']} seed {seed}")
    t0 = time.time()
    while not os.path.exists(os.path.join(Q, "done", qn)):
        if os.path.exists(os.path.join(Q, "STOP")): return None
        time.sleep(15)
    finals = [v for v in glob.glob(os.path.join(out, "*.mp4")) if re.search(r"__seed_\d+\.mp4$", v)]
    prev = glob.glob(os.path.join(out, "*-preview_step30.mp4.score.json")); s30 = json.load(open(prev[0])) if prev else None
    res = judge(sc, finals[0]) if finals else dict(y=0, stopped30=True)
    if finals:
        m = NZ.measure_goal(finals[0], seg.scene(sc), c["cmd"])
        if m: open(DIRS, "a").write(json.dumps(dict(kind="goal", scene=sc, tid=tid, err=m["err"])) + "\n")
    t = dict(tid=tid, scene=sc, round=k, seed=seed, th=c["th"], cmd=c["cmd"], thB=c["thB"], prompt=c["prompt"], caption=c["caption"],
             choice={kk: c[kk] for kk in ("p_phys", "prior", "post", "post_sd", "sample", "n_pool", "prompt_offsets", "fallback")},
             noise=c["noise"], s30=s30, full=bool(finals), judge=res, y=res["y"],
             video=os.path.relpath(finals[0], EXP) if finals else None, sec=round(time.time() - t0))
    open(TRIALS, "a").write(json.dumps(t, ensure_ascii=False, default=float) + "\n")
    log(tid, "full", t["full"], "y", t["y"], {kk: res.get(kk) for kk in ("seq_ok", "early_A", "early_B")})
    return t


def summary():
    tr = jl(TRIALS)
    L = ["# 17 進度（自動產生）\n", f"更新：{time.strftime('%m-%d %H:%M')}；{len(tr)}/32 支；自動成功 {sum(t['y'] for t in tr)}\n",
         "| 編號 | 場景 | θ / 指令 | prompt | B | 物理 P → 先驗 → 後驗 | 跑完 | 自動成功 | 提早動 A / B |", "|---|---|---|---|---|---|---|---|---|"]
    for t in tr:
        j = t["judge"]; ch = t["choice"]
        L.append(f"| {t['tid']} | {t['scene']} | {t['th']:.0f} / {t['cmd']} | {t['prompt']} | {t['thB']} | {ch['p_phys']} → {ch['prior']} → {ch['post']} | "
                 f"{int(t['full'])} | {t['y']} | {j.get('early_A', '—')} / {j.get('early_B', '—')} |")
    L.append("\n## prompt\n\n| prompt | 支數 | 自動成功 |\n|---|---|---|")
    for p in PROMPTS:
        a = [t for t in tr if t["prompt"] == p]; L.append(f"| {p} | {len(a)} | {sum(t['y'] for t in a)} |")
    L.append(f"\n- 有自動成功的場景：{sorted({t['scene'] for t in tr if t['y']})}（都要使用者確認）")
    open(os.path.join(RES, "summary17.md"), "w").write("\n".join(L) + "\n")


def main():
    os.makedirs(os.path.join(Q, "done"), exist_ok=True); log("bo17 start")
    for k in range(1, N_PER + 1):
        for sc in seg.ORDER:
            trials = jl(TRIALS)
            if any(t["tid"] == f"g{k}_{sc}" for t in trials): continue
            if run_one(k, sc, trials) is None:
                log("STOP"); summary(); return
            summary()
    log("ALL DONE")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dry":
        for sc in seg.ORDER:
            c = choose(sc, [], np.random.default_rng(1700))
            print(f"{sc:6s} θ {c['th']:4.0f} cmd {c['cmd']:6} {c['prompt']} B {c['thB']} errA {c['errA']:.0f} errB {c['errB']:.0f} P {c['p_phys']} pool {c['n_pool']}")
            print("      ", c["caption"])
    else:
        main()
