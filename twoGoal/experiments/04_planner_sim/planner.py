"""
雙目標規劃器 v0：在同一批候選推法上比較三種選法，並建立「只改第二支箭頭」的配對案例。

目標：對 A、B 各給一個箭頭方向 θ（桌面座標，0°=+x、90°=+y）。
成功：該球第一次被撞時收到的衝量方向，和箭頭差 ≤ τ（預設 15°），且衝量大小 ≥ j_min。兩顆都成功才算雙目標成功。

三種規劃器（同一批候選、同一個模擬器）：
  first   ：只看 A，選 A 誤差最小的推法
  seq     ：先依 A 取前 k 名，再從中選 B 誤差最小的
  joint   ：同時看兩個目標，選「兩個目標中較差的那個的餘裕」最大的（max-min）
另外報告「執行雜訊下的成功率」：推法角度 ±σ、阻力和恢復係數小幅變動，重跑幾十次。
用法：goal-force/venv/bin/python twoGoal/experiments/04_planner_sim/planner.py   （只用 CPU）
"""
import json, os, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from billiards2d import Sim, ang, adiff, R, TABLE  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TAU = 15.0
MIN_OK = 15            # 配對案例裡，每支 B 箭頭至少要有幾個推法做得到
J_MIN = 0.05            # 衝量大小下限（m/s）；太小等於只是擦到
SPEEDS = np.array([0.8, 1.2, 1.6, 2.0, 2.5])
DENSE_ANG = np.arange(0, 360, 0.5)   # 參考用的密集網格：720 × 5 = 3600 個候選


def grid(angs, speeds):
    A, S = np.meshgrid(angs, speeds, indexing="ij")
    return A.ravel(), S.ravel()


def goal_err(res, ball, theta):
    """每個候選對某顆球目標的方向誤差（沒被撞或衝量太小 = 180）。"""
    J = res["first_J"][:, ball]
    mag = np.linalg.norm(J, axis=-1)
    err = adiff(ang(J[:, 0], J[:, 1]), theta)
    return np.where(mag >= J_MIN, err, 180.0)


def choose(errA, errB, planner, k=20):
    if planner == "first":
        return int(np.lexsort((np.arange(len(errA)), errA))[0])
    if planner == "seq":
        top = np.argsort(errA, kind="stable")[:k]
        return int(top[np.argmin(errB[top])])
    if planner == "joint":
        margin = np.minimum(TAU - errA, TAU - errB)
        return int(np.argmax(margin))
    raise ValueError(planner)


def noisy_success(sim_kw, pos, cue, A, B, thA, thB, a, s, n=30, sigma_deg=1.0, rng=None):
    """執行雜訊：推的方向 ±σ、速度 ±5%、阻力與恢復係數 ±10%。回傳雙目標成功的比例。"""
    rng = rng or np.random.default_rng(0)
    ok = 0
    for _ in range(n):
        kw = dict(sim_kw)
        kw["decel"] = kw.get("decel", 0.15) * rng.uniform(0.9, 1.1)
        kw["e_ball"] = min(1.0, kw.get("e_ball", 0.95) * rng.uniform(0.95, 1.05))
        res = Sim(**kw).run(pos, cue, [a + rng.normal(0, sigma_deg)], [s * rng.uniform(0.95, 1.05)])
        ok += int(goal_err(res, A, thA)[0] <= TAU and goal_err(res, B, thB)[0] <= TAU)
    return ok / n


def random_scene(rng, n_extra=0):
    W, H = TABLE
    while True:
        pts = np.column_stack([rng.uniform(0.15, W - 0.15, 3 + n_extra), rng.uniform(0.15, H - 0.15, 3 + n_extra)])
        dmin = min(np.linalg.norm(pts[i] - pts[j]) for i in range(len(pts)) for j in range(i + 1, len(pts)))
        if dmin > 6 * R:
            return pts  # 0 = 母球 C、1 = A、2 = B


def make_pair(rng, sim, dense):
    """找一個配對案例：固定 A 箭頭，兩支 B 箭頭各自可行、但需要不同推法。失敗回傳 None。"""
    pos = random_scene(rng)
    res = sim.run(pos, 0, *dense)
    JA = res["first_J"][:, 1]; JB = res["first_J"][:, 2]
    hitA = np.linalg.norm(JA, axis=-1) >= J_MIN
    hitB = np.linalg.norm(JB, axis=-1) >= J_MIN
    if hitA.sum() < 50:
        return None
    angA = ang(JA[:, 0], JA[:, 1]); angB = ang(JB[:, 0], JB[:, 1])
    # A 的箭頭：選一個「很多推法都能達成」的方向（第一目標有多種合格推法）
    best = None
    for thA in np.arange(0, 360, 5):
        okA = hitA & (adiff(angA, thA) <= TAU)
        cand = okA & hitB
        if cand.sum() < 10:
            continue
        spread = np.ptp(np.unwrap(np.radians(np.sort(angB[cand]))))
        if best is None or (cand.sum(), spread) > best[:2]:
            best = (cand.sum(), spread, thA, okA)
    if best is None:
        return None
    _, _, thA, okA = best
    # 兩支 B 箭頭：在「A 合格」的推法裡，找 B 方向最常出現的兩個方向（相差 ≥ 3τ，保證兩個合格集合不重疊），
    # 而且各自至少有 MIN_OK 個推法做得到（避免只靠一兩個極端推法）。
    cnt = {th: int((okA & hitB & (adiff(angB, th) <= TAU)).sum()) for th in np.arange(0, 360, 5)}
    th1 = max(cnt, key=cnt.get)
    far = {th: c for th, c in cnt.items() if adiff(th, th1) >= 3 * TAU}
    if not far:
        return None
    th2 = max(far, key=far.get)
    if cnt[th1] < MIN_OK or cnt[th2] < MIN_OK:
        return None
    s1 = okA & hitB & (adiff(angB, th1) <= TAU); s2 = okA & hitB & (adiff(angB, th2) <= TAU)
    assert not (s1 & s2).any()
    return dict(pos=pos.tolist(), thA=float(thA), thB=[float(th1), float(th2)],
                n_okA=int(okA.sum()), n_ok1=int(s1.sum()), n_ok2=int(s2.sum()))
    return None


def draw_case(path, pos, thA, thB, trajs, labels, title):
    """俯視圖：每個規劃器一欄，畫出選中推法的軌跡。"""
    W, H = TABLE; S = 300; pad = 20
    cw, chh = int(W * S) + 2 * pad, int(H * S) + 2 * pad
    img = Image.new("RGB", (cw * len(trajs), chh + 60), "white"); d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    cols = [(255, 255, 255), (220, 30, 30), (40, 90, 230)]
    for c, (tr, lab) in enumerate(zip(trajs, labels)):
        ox = c * cw
        P = lambda x, y: (ox + pad + x * S, pad + (H - y) * S)
        d.rectangle([P(0, H), P(W, 0)], fill=(20, 120, 60), outline=(90, 50, 20), width=6)
        for b in range(3):
            pts = [P(*tr[t, b]) for t in range(len(tr))]
            d.line(pts, fill=cols[b], width=2)
            x, y = P(*pos[b]); rr = R * S
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=cols[b], width=2)
            x2, y2 = P(*tr[-1, b]); d.ellipse([x2 - rr, y2 - rr, x2 + rr, y2 + rr], fill=cols[b])
        for b, th in ((1, thA), (2, thB)):
            x, y = P(*pos[b]); u = np.radians(th)
            d.line([(x, y), (x + 60 * np.cos(u), y - 60 * np.sin(u))], fill=(255, 220, 0), width=4)
        d.text((ox + pad, chh + 4), lab, fill="black", font=font)
    d.text((pad, chh + 36), title, fill="black", font=font)
    img.save(path)


def main(n_pairs=20, seed=0, n_plan=0):
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(seed)
    sim = Sim(); sim_kw = {}
    dense = grid(DENSE_ANG, SPEEDS)
    pairs = []; t0 = time.time(); tries = 0
    while len(pairs) < n_pairs and tries < 300:
        tries += 1
        pr = make_pair(rng, sim, dense)
        if pr:
            pairs.append(pr); print(f"pair {len(pairs)}/{n_pairs} (tries {tries}, {time.time()-t0:.0f}s)", flush=True)
    planners = ["first", "seq", "joint"]
    rows = []
    for pi, pr in enumerate(pairs):
        pos = np.array(pr["pos"])
        # 規劃器用較少的隨機候選（同一批給三種規劃器），密集網格只用來建立配對
        if n_plan:  # 隨機候選
            a = rng.uniform(0, 360, n_plan); s = rng.choice(SPEEDS, n_plan)
        else:       # 和建立配對用的同一個密集網格
            a, s = dense
        t1 = time.time(); res = sim.run(pos, 0, a, s); t_sim = time.time() - t1
        errA = goal_err(res, 1, pr["thA"])
        for vi, thB in enumerate(pr["thB"]):
            errB = goal_err(res, 2, thB)
            for pl in planners:
                c = choose(errA, errB, pl)
                ok = bool(errA[c] <= TAU and errB[c] <= TAU)
                rob = noisy_success(sim_kw, pos, 0, 1, 2, pr["thA"], thB, a[c], s[c], rng=np.random.default_rng(pi * 10 + vi))
                rows.append(dict(pair=pi, version=vi, planner=pl, angle=round(float(a[c]), 2), speed=float(s[c]),
                                 errA=round(float(errA[c]), 1), errB=round(float(errB[c]), 1), success=ok,
                                 robust=round(rob, 2), sim_sec=round(t_sim, 2), n_cand=len(a)))
        if pi < 3:  # 前 3 組畫圖
            for vi, thB in enumerate(pr["thB"]):
                sel = [r for r in rows if r["pair"] == pi and r["version"] == vi]
                tr = [Sim().run(pos, 0, [r["angle"]], [r["speed"]], record_traj=True)["traj"][:, 0] for r in sel]
                labs = [f"{r['planner']}: {r['angle']:.0f}° v={r['speed']} | errA {r['errA']} errB {r['errB']} | "
                        f"{'OK' if r['success'] else 'fail'} | noise {r['robust']:.0%}" for r in sel]
                draw_case(os.path.join(OUT, f"pair{pi}_v{vi}.png"), pos, pr["thA"], thB, tr, labs,
                          f"pair {pi} version {vi}: white=cue C, red=A (arrow {pr['thA']:.0f}°), blue=B (arrow {thB:.0f}°). "
                          f"yellow = goal arrows; thin lines = trajectories; filled = stop points")
    json.dump(dict(pairs=pairs, rows=rows), open(os.path.join(OUT, "results.json"), "w"), indent=1)
    # ---- 摘要
    lines = ["| 規劃器 | 雙目標成功率（每個版本） | 配對成功率（兩個版本都成功） | 雜訊下平均成功率 |", "|---|---|---|---|"]
    for pl in planners:
        rs = [r for r in rows if r["planner"] == pl]
        succ = np.mean([r["success"] for r in rs])
        pair_ok = np.mean([all(r["success"] for r in rs if r["pair"] == p) for p in range(len(pairs))])
        rob = np.mean([r["robust"] for r in rs])
        lines.append(f"| {pl} | {succ:.0%} | {pair_ok:.0%} | {rob:.0%} |")
    sim_t = np.mean([r["sim_sec"] for r in rows])
    summary = "\n".join(lines) + f"\n\n配對數 {len(pairs)}（嘗試 {tries} 個隨機場景），每次規劃 {rows[0]['n_cand']} 個候選，模擬耗時平均 {sim_t:.2f} 秒（CPU）。\n"
    open(os.path.join(OUT, "summary.md"), "w").write(summary)
    print(summary)


if __name__ == "__main__":
    main()
