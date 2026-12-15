"""
16 分段執行（README 的流程 0–3）：每段一支單箭頭目標力，檢查 → 反思修改 → 重做 / 往下一段 / 重新規劃。
- 規劃：results/plans16.json（plan16.py，07 的模擬器）。
- 生成：gpu_server.sh 的 queue/（一次一支）。第 30 步 check16.py 只在被撞的球提早動時停。
- 每段最多 3 次、每個場景最多 6 次（pool3 9 次）。
- 人工確認：pool7、pool4、pool6b 的第 1 段通過時先停下來等使用者（results/review16.json：{"工作編號": 1 或 0}），
  其他場景照常往下跑。使用者和驗證器不一致 → 之後所有場景的第 1 段都要確認。
- 第 1 段（或 bank 第 2 段）就把整個順序做完 → 不用下一段，等使用者確認。
狀態存在 results/state16.json（重新啟動會接著跑）。紀錄：results/runs16.jsonl、results/summary16.md、logs/run16.out。
用法：setsid nohup python run16.py > logs/run16.out 2>&1 < /dev/null &      停止：touch queue/STOP
"""
import csv, glob, json, os, re, shutil, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import seg, analyze  # noqa: E402

Q = os.path.join(HERE, "queue"); RES = os.path.join(HERE, "results"); CSVD = os.path.join(HERE, "data", "csv")
STATE = os.path.join(RES, "state16.json"); RUNS = os.path.join(RES, "runs16.jsonl"); REVIEW = os.path.join(RES, "review16.json")
PY = os.path.abspath(os.path.join(EXP, "..", "..", "goal-force", "venv", "bin", "python"))
PLANS = json.load(open(os.path.join(RES, "plans16.json")))
GATE = ["pool7", "pool4", "pool6b"]
MAX_STAGE, MAX_SCENE, MAX_SCENE_BANK = 3, 6, 9
FORCE = 400.0
FIELDS = ["image", "projectile_force_angle", "projectile_force_magnitude", "projectile_coordx", "projectile_coordy",
          "projectile_mass", "target_indirect_force_angle", "target_indirect_force_magnitude", "target_coordx",
          "target_coordy", "target_mass", "width", "height", "caption", "target_start_frame"]


def log(*a):
    print(time.strftime("[%m-%d %H:%M:%S]"), *a, flush=True)


def load_state():
    if os.path.exists(STATE): return json.load(open(STATE))
    st = dict(counter=0, gate_all=False, scenes={})
    for sc in seg.ORDER:
        st["scenes"][sc] = dict(status="running", stage=1, plan_i=0, n_gen=0, n_stage={"1": 0, "2": 0, "3": 0},
                                mods=dict(delay=0, emph=None, rot=0.0, rotated=False), mem={}, wait=None, history=[])
    return st


def save_state(st):
    json.dump(st, open(STATE + ".tmp", "w"), indent=1); os.replace(STATE + ".tmp", STATE)


def reset_mods(s):
    s["mods"] = dict(delay=0, emph=None, rot=0.0, rotated=False)


# ---------------- 一支生成 ----------------
def write_csv(path, img, prj, tgt, th, cap, delay):
    """image 只寫檔名：載入程式自己會加 images/（12/10 第一次寫成 images/…，找不到圖、工作直接跳過）。"""
    row = dict(image=img, projectile_force_angle=-1, projectile_force_magnitude=-1, projectile_coordx=int(round(prj[0])),
               projectile_coordy=int(round(seg.H - prj[1])), projectile_mass=-1, target_indirect_force_angle=round(float(th) % 360, 1),
               target_indirect_force_magnitude=FORCE, target_coordx=int(round(tgt[0])), target_coordy=int(round(seg.H - tgt[1])),
               target_mass=-1, width=seg.W, height=seg.H, caption=cap, target_start_frame=int(delay))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerow(row)


def generate(st, sc, stage, img_src, prj, tgt, th, cap, delay, check, starts, r):
    st["counter"] += 1; k = st["counter"]; s = st["scenes"][sc]
    jid = f"{k:03d}_{sc}_s{stage}_a{s['n_stage'][str(stage)] + 1}"; seed = 16000 + k
    os.makedirs(os.path.join(CSVD, "images"), exist_ok=True)
    img = f"{jid}.png"; shutil.copy(img_src, os.path.join(CSVD, "images", img))
    cpath = os.path.join(CSVD, f"{jid}.csv"); write_csv(cpath, img, prj, tgt, th, cap, delay)
    out = os.path.join(HERE, "outputs", sc, jid); os.makedirs(out, exist_ok=True)
    spec = os.path.join(out, "spec.json")
    json.dump(dict(check=check, starts=[list(map(float, p)) for p in starts], r=r), open(spec, "w"))
    job = dict(csv=cpath, seed=seed, output_dir=out, preview_steps=[30], mode="check",
               check_cmd=f"{PY} {os.path.join(HERE, 'check16.py')} {{preview}} {spec}")
    jf = os.path.join(Q, f"{jid}.json")
    if not os.path.exists(os.path.join(Q, "done", f"{jid}.json")):
        json.dump(job, open(jf + ".tmp", "w"), indent=1); os.replace(jf + ".tmp", jf)
    s["n_gen"] += 1; s["n_stage"][str(stage)] += 1; save_state(st)
    log(jid, f"seed {seed} goal {th:.1f} delay {delay} | {cap}")
    while not os.path.exists(os.path.join(Q, "done", f"{jid}.json")):
        if os.path.exists(os.path.join(Q, "STOP")): return None
        time.sleep(15)
    finals = [v for v in glob.glob(os.path.join(out, "*.mp4")) if re.search(r"__seed_\d+\.mp4$", v)]
    prev = glob.glob(os.path.join(out, "*-preview_step30.mp4.score.json"))
    return dict(jid=jid, seed=seed, video=finals[0] if finals else None, s30=json.load(open(prev[0])) if prev else None,
                goal=round(float(th), 1), delay=delay, caption=cap)


def record(sc, stage, g, a, decision):
    row = dict(scene=sc, stage=stage, jid=g["jid"], seed=g["seed"], goal=g["goal"], delay=g["delay"], caption=g["caption"],
               video=os.path.relpath(g["video"], EXP) if g["video"] else None, stopped30=g["video"] is None,
               diag=a.get("diag"), passed=a.get("passed"), decision=decision,
               info={k: v for k, v in a.items() if k not in ("diag", "passed")}, time=time.strftime("%m-%d %H:%M"))
    open(RUNS, "a").write(json.dumps(row, ensure_ascii=False, default=float) + "\n")


# ---------------- 每段的輸入 ----------------
def stage_inputs(sc, s):
    S = seg.scene(sc); r = S["r"]; cue, a_name, b_name, _, _ = seg.names(sc); m = s["mods"]; stage = s["stage"]
    if stage == 1:
        c = PLANS[sc]["cands"][s["plan_i"]]
        img = os.path.join(EXP, "11_wm_plan", "data", "images", f"{sc}.png")
        cap = seg.caption(sc, 1, thA=c["thA"], emph=m["emph"])
        return dict(img=img, prj=S["C"], tgt=S["A"], th=c["thA"] - m["rot"], cap=cap, check="A", starts=[S["C"], S["A"]],
                    track=[S["C"], S["A"], S["B"]], r=r, cand=c)
    m1 = s["mem"]["s1"]; pC, pA, pB = [np.array(p) for p in m1["pos_cut"]]
    if S["kind"] == "bank" and stage == 2:
        cap = seg.caption(sc, 2, thA=m1["thA_meas"], emph=m["emph"])
        return dict(img=m1["frame"], prj=pC, tgt=pA, th=m1["thA_meas"] - m["rot"], cap=cap, check="none", starts=[pA, pB],
                    track=[pA, pB, pC], r=r)
    if S["kind"] == "bank":         # 第 3 段：從反彈後的切點，A 去撞 B
        m2 = s["mem"]["s2"]; pA, pB, pC = [np.array(p) for p in m2["pos_cut"]]
        cap = seg.caption(sc, 3, thB=m2["pred"]["thB"], emph=m["emph"])
        return dict(img=m2["frame"], prj=pA, tgt=pB, th=m2["pred"]["thB"] - m["rot"], cap=cap, check="B", starts=[pA, pB],
                    track=[pA, pB, pC], r=r, pred=m2["pred"], speed=m2["speed"])
    hitter, other = (pA, pC) if S["kind"] == "chain" else (pC, pA)
    cap = seg.caption(sc, 2, thA=m1["hitter_dir"], thB=m1["pred"]["thB"], emph=m["emph"])
    return dict(img=m1["frame"], prj=hitter, tgt=pB, th=m1["pred"]["thB"] - m["rot"], cap=cap, check="B", starts=[hitter, pB],
                track=[hitter, pB, other], r=r, pred=m1["pred"], speed=m1["speed"])


def emph_sentence(sc, s):
    S = seg.scene(sc); cue, a, b, _, _ = seg.names(sc)
    if s["stage"] == 1: return f"The cue stick pushes the {cue} hard, and the {cue} starts rolling right away."
    if S["kind"] == "bank" and s["stage"] == 2: return f"The {a} is already rolling fast toward the cushion."
    hitter = cue if S["kind"] == "carom" else a
    return f"The {hitter} is already rolling fast toward the {b}, and only the {hitter} hits the {b}."


# ---------------- 反思（README 第 3 步的表） ----------------
def reflect(sc, s, a, inp):
    """失敗 → 改下一次（回傳決定的文字）。"""
    m = s["mods"]; d = a.get("diag")
    if d in ("early_A", "early_B"):
        if m["delay"] == 0 and (s["stage"] == 1 or "pred" in inp):     # bank 第 2 段（目標力在 A）不延後
            if s["stage"] == 1: m["delay"] = max(int(inp["cand"]["tA_frame"]), 8)
            else: m["delay"] = int(np.clip(inp["pred"]["dist"] / max(inp["speed"], 1.0), 6, 60))
            return f"延後目標力到第 {m['delay']} 幀"
        return "換種子"
    if d in ("cue_still", "hitter_still", "wrong_hitter", "B_not_hit", "no_bounce"):
        if not m["emph"]:
            m["emph"] = emph_sentence(sc, s); return "caption 加強：" + m["emph"]
        return "換種子"
    if d == "dir_miss" and s["stage"] == 1:
        if not m["rotated"] and a.get("delta") is not None and abs(a["delta"]) >= 3:
            m["rot"] = float(a["delta"]); m["rotated"] = True; return f"目標力反向補償 {a['delta']:+.1f}°"
        if s["plan_i"] + 1 < len(PLANS[sc]["cands"]):
            s["plan_i"] += 1; reset_mods(s); return f"重新規劃：07 的第 {s['plan_i'] + 1} 個候選（θA' {PLANS[sc]['cands'][s['plan_i']]['thA']}）"
    return "換種子"


def analyze_gen(sc, s, g, inp):
    S = seg.scene(sc); r = S["r"]
    if g["video"] is None:
        e = (g["s30"] or {}).get("early")
        return dict(passed=False, diag=("early_A" if s["stage"] == 1 else "early_B") if e else "gen_fail", s30=g["s30"])
    if s["stage"] == 1: return analyze.stage1(g["video"], S, inp["cand"])
    if S["kind"] == "bank" and s["stage"] == 2: return analyze.bank_stage2(g["video"], inp["track"], r, inp["th"])
    return analyze.hit_stage(g["video"], inp["track"], r)


def last_stage(sc):
    return 3 if seg.scene(sc)["kind"] == "bank" else 2


def finish(st, sc, s, complete_at):
    """把通過的各段接起來，08 驗證器判整支（使用者的成功定義 seq_ok），等使用者確認。"""
    S = seg.scene(sc); parts = []
    for k in range(1, complete_at + 1):
        mm = s["mem"][f"s{k}"]
        a0 = 0 if k == 1 else 1
        parts.append((mm["video"], a0, None if k == complete_at else mm["cut"]))
    out = os.path.join(HERE, "outputs", sc, f"final_{sc}.mp4"); seg.stitch(parts, out)
    from verifier import judge
    try:
        j = judge(out, S["C"].tolist(), S["A"].tolist(), S["B"].tolist(), S["thA"], S["thB"], S["r"]); j.pop("traj", None)
    except Exception as ex:
        j = dict(error=str(ex))
    s["status"] = "done_auto"; s["final"] = dict(video=os.path.relpath(out, EXP), stages=complete_at, seq_ok=j.get("seq_ok"),
                                                   verifier=j, n_gen=s["n_gen"])
    log(sc, "DONE (auto)", "stages", complete_at, "seq_ok", j.get("seq_ok"), out)


def step(st, sc):
    s = st["scenes"][sc]; inp = stage_inputs(sc, s)
    g = generate(st, sc, s["stage"], inp["img"], inp["prj"], inp["tgt"], inp["th"], inp["cap"], s["mods"]["delay"], inp["check"], inp["starts"], inp["r"])
    if g is None: return False
    a = analyze_gen(sc, s, g, inp); stage = s["stage"]
    if a.get("passed"):
        mm = dict(video=g["video"], jid=g["jid"], **{k: a.get(k) for k in ("cut", "pos_cut", "pred", "speed", "thA_meas", "hitter_dir")})
        if a.get("cut") is not None and not a.get("complete"):
            mm["frame"] = os.path.join(os.path.dirname(g["video"]), f"cut_{a['cut']}.png"); seg.save_frame(g["video"], a["cut"], mm["frame"])
        s["mem"][f"s{stage}"] = mm
        complete = a.get("complete") or stage == last_stage(sc)
        if stage == 1 and (sc in GATE or st["gate_all"]):
            s["status"] = "waiting_review"; s["wait"] = dict(jid=g["jid"], complete=bool(complete), video=os.path.relpath(g["video"], EXP))
            dec = "等使用者確認第 1 段"
        elif complete:
            finish(st, sc, s, stage); dec = "完成（等使用者確認）"
        else:
            s["stage"] += 1; reset_mods(s); dec = f"通過 → 第 {s['stage']} 段"
    else:
        dec = reflect(sc, s, a, inp)
    record(sc, stage, g, a, dec); s["history"].append(dict(jid=g["jid"], diag=a.get("diag"), decision=dec))
    log(g["jid"], "→", a.get("diag"), "|", dec)
    cap_scene = MAX_SCENE_BANK if seg.scene(sc)["kind"] == "bank" else MAX_SCENE
    if s["status"] == "running":
        if s["n_stage"][str(s["stage"])] >= MAX_STAGE or s["n_gen"] >= cap_scene:
            s["status"] = "failed"; s["failed_at"] = s["stage"]; log(sc, "FAILED at stage", s["stage"], "after", s["n_gen"], "generations")
    save_state(st); summary(st); return True


def apply_reviews(st):
    rv = json.load(open(REVIEW)) if os.path.exists(REVIEW) else {}
    for sc, s in st["scenes"].items():
        w = s.get("wait")
        if s["status"] != "waiting_review" or not w or w["jid"] not in rv: continue
        ok = bool(rv[w["jid"]]); s["wait"] = None; s["status"] = "running"
        s["history"].append(dict(jid=w["jid"], review=ok))
        if ok:
            if w["complete"]: finish(st, sc, s, 1)
            else: s["stage"] = 2; reset_mods(s)
            log(sc, "使用者確認第 1 段：成功")
        else:
            st["gate_all"] = True; s["mem"].pop("s1", None); s["mods"]["emph"] = s["mods"]["emph"]
            log(sc, "使用者確認第 1 段：失敗（和驗證器不一致 → 之後所有場景的第 1 段都要確認）")
            if s["n_stage"]["1"] >= MAX_STAGE or s["n_gen"] >= MAX_SCENE:
                s["status"] = "failed"; s["failed_at"] = 1
    save_state(st)


def summary(st):
    L = ["# 16 進度（自動產生）\n", f"更新：{time.strftime('%m-%d %H:%M')}；生成 {st['counter']} 次；第 1 段全部要確認：{st['gate_all']}\n",
         "| 場景 | 類型 | 狀態 | 段 | 生成次數 | 07 候選 | 紀錄 |", "|---|---|---|---|---|---|---|"]
    for sc in seg.ORDER:
        s = st["scenes"][sc]
        hist = "；".join(f"{h['jid'].split('_', 1)[1]}:{h.get('diag', 'review=' + str(h.get('review')))}" for h in s["history"])
        stt = s["status"] + (f"（{s['final']['video']}）" if s.get("final") else "") + (f"（等確認 {s['wait']['video']}）" if s.get("wait") else "")
        L.append(f"| {sc} | {seg.scene(sc)['kind']} | {stt} | {s['stage']} | {s['n_gen']} | {s['plan_i'] + 1} | {hist} |")
    pend = [(sc, s["wait"]) for sc, s in st["scenes"].items() if s.get("wait")]
    if pend:
        L.append("\n## 等使用者確認（在 results/review16.json 寫 {\"工作編號\": 1 或 0}）\n")
        for sc, w in pend: L.append(f"- {w['jid']}：{w['video']}（{'整個順序已完成' if w['complete'] else '第 1 段'}）")
    open(os.path.join(RES, "summary16.md"), "w").write("\n".join(L) + "\n")


def main():
    os.makedirs(os.path.join(Q, "done"), exist_ok=True); os.makedirs(os.path.join(HERE, "logs"), exist_ok=True)
    st = load_state(); save_state(st); summary(st); log("run16 start")
    while not os.path.exists(os.path.join(Q, "STOP")):
        apply_reviews(st)
        todo = [sc for sc in seg.ORDER if st["scenes"][sc]["status"] == "running"]
        if todo:
            if not step(st, todo[0]): break
            continue
        if any(s["status"] == "waiting_review" for s in st["scenes"].values()):
            time.sleep(60); continue
        break
    summary(st); log("run16 end")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dry":
        st = load_state()
        for sc in seg.ORDER:
            i = stage_inputs(sc, st["scenes"][sc]); print(sc, round(i["th"], 1), i["cap"])
    else:
        main()
