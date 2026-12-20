"""
17 第 2 步：規劃（10 的學習式規劃器 + 09 的替代目標 + 第 1 步量到的 Goal Force 雜訊）。只用 CPU。

每個場景：
  1. 提案（10）：inverse model 對使用者目標的前 200 個推法 ∪ forward model 預測「有效、不碰邊」的全部推法
     （= 09 的「做得到的目標組合」，由 forward model 學出來，不用窮舉模擬）。
  2. 驗證（07 / 10 的模擬器）：只模擬提案；順序對（母球先撞 A、A 比 B 先）＋ 不碰邊用幾何判斷（16：07 的碰邊次數連母球撞完 A 碰框都算）。
     接力 = A 的直線碰得到 B；開侖 = 母球撞 A 後的切線碰得到 B、A 的直線碰不到 B；bank（pool3）= A 碰畫面邊框反彈一次後碰得到 B。
  3. 穩健度（新）：照第 1 步量到的雜訊（LOSO：不含這個場景）抽 400 次，算「順序成功」的機率：
     - 17a 直接力：推的方向 + N(0, σ_push)，撞擊後 A 的方向 = 連心線 + N(0, σ_coll)；
     - 17b 目標力：A 的方向 = 規劃的 θA + N(0, σ_goal)。
     開侖時母球撞完的方向和 A 垂直（等質量碰撞），側邊照推的方向。
  4. 選（09 的替代目標）：成功機率 ≥ 這個場景最高的 0.8 倍的推法裡，選離使用者箭頭最近的（max(A 誤差, B 誤差) 最小）。
     A、B 都在 15° 內 = 使用者的目標；否則 = 替代目標。
輸出：results/plans17.json、results/plans17.md（含每個場景兩組的 caption）。用法：python plan17.py
"""
import json, os, sys
import numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
for p in ("10_learned_planner", "16_stagewise_gf", "15_physics_gf_step30"): sys.path.insert(0, os.path.join(EXP, p))
from models import Policy, WorldModel, N_DIST, DISTS  # noqa: E402
import gen_data as G  # noqa: E402
import seg  # noqa: E402
import physics as PH  # noqa: E402  只用 15 的 caption 寫法

K_PROP, N_MC, KEEP = 200, 400, 0.8
RNG = np.random.default_rng(17)
NOISE = json.load(open(os.path.join(HERE, "results", "noise17.json")))["loso"]
LP = os.path.join(EXP, "10_learned_planner")
pol = Policy(); pol.load_state_dict(torch.load(os.path.join(LP, "ckpt", "policy.pt"))); pol.eval()
wm = WorldModel(); wm.load_state_dict(torch.load(os.path.join(LP, "ckpt", "world.pt"))); wm.eval()


def U(a):
    a = np.radians(a); return np.stack([np.cos(a), -np.sin(a)], -1)          # 影像座標（y 向下）


def angv(v):
    return np.degrees(np.arctan2(-v[..., 1], v[..., 0])) % 360


def ray_hit(P, n, B, r, tmax=np.inf):
    """向量化：從 P 沿單位向量 n 走（距離 < tmax）會不會碰到 B（球心距離 < 2.6r）。"""
    d = B - P; t = (d * n).sum(-1); perp = np.abs(n[..., 0] * d[..., 1] - n[..., 1] * d[..., 0])
    return (t > 0) & (perp < seg.CONTACT * r) & (t < tmax)


def wall(P, n, r):
    """從 P 沿 n 碰到畫面邊框（扣掉半徑）的距離、碰撞點、反射後的方向。"""
    with np.errstate(divide="ignore", invalid="ignore"):
        tx = np.where(n[..., 0] > 0, (seg.W - r - P[..., 0]) / n[..., 0], np.where(n[..., 0] < 0, (r - P[..., 0]) / n[..., 0], np.inf))
        ty = np.where(n[..., 1] > 0, (seg.H - r - P[..., 1]) / n[..., 1], np.where(n[..., 1] < 0, (r - P[..., 1]) / n[..., 1], np.inf))
    t = np.minimum(tx, ty); Q = P + n * t[..., None]
    m = n.copy(); m[..., 0] = np.where(tx <= ty, -n[..., 0], n[..., 0]); m[..., 1] = np.where(ty < tx, -n[..., 1], n[..., 1])
    return t, Q, m


def order_ok(S, nA, side):
    """A 的方向 nA（單位向量，可以是很多個）→ 順序成功（B 被對的球撞到）。side：開侖時母球往 A 的哪一側偏（+1/-1）。"""
    A, B, r, k = S["A"], S["B"], S["r"], S["kind"]
    hitAB = ray_hit(A, nA, B, r)
    if k == "chain": return hitAB
    if k == "carom":
        Pc = A - 2 * r * nA
        t = np.stack([-nA[..., 1], nA[..., 0]], -1) * np.asarray(side)[..., None]          # 和 A 垂直
        return (~hitAB) & ray_hit(Pc, t, B, r)
    tw, Q, m = wall(A, nA, r)                                        # bank：先碰邊再撞 B
    return (~ray_hit(A, nA, B, r, tw)) & ray_hit(Q, m, B, r)


def push_geo(S, phi):
    """推的方向 phi（很多個）→ 母球先撞到 A？撞擊時的連心線方向、側邊。"""
    C, A, B, r = S["C"], S["A"], S["B"], S["r"]; u = U(phi)
    d = A - C; t = (d * u).sum(-1); cr = u[..., 0] * d[..., 1] - u[..., 1] * d[..., 0]
    hit = (t > 0) & (np.abs(cr) < 2 * r)
    s = t - np.sqrt(np.clip(4 * r * r - cr ** 2, 0, None)); Pc = C + u * s[..., None]
    nA = A - Pc; nA = nA / np.linalg.norm(nA, axis=-1, keepdims=True)
    dB = B - C; tB = (dB * u).sum(-1); crB = np.abs(u[..., 0] * dB[..., 1] - u[..., 1] * dB[..., 0])
    bfirst = (tB > 0) & (crB < 2 * r) & (tB < t)
    tang = u - (u * nA).sum(-1, keepdims=True) * nA                  # 母球撞完的方向（切線）；side = 它在 nA 轉 +90° 的那側
    side = np.sign(tang[..., 0] * -nA[..., 1] + tang[..., 1] * nA[..., 0]); side[side == 0] = 1.0
    return hit & ~bfirst, angv(nA), side


def thB_geo(S, thA, side):
    """B 被撞的方向（幾何）：撞 B 的球的直線 → 撞擊時的連心線。"""
    A, B, r, k = S["A"], S["B"], S["r"], S["kind"]; nA = U(np.array(thA))
    if k == "chain": h = seg.ray_hit(A, thA, B, r)
    elif k == "carom":
        t = np.array([-nA[1], nA[0]]) * side; h = seg.ray_hit(A - 2 * r * nA, seg.ang(t), B, r)
    else:
        tw, Q, m = wall(A[None], nA[None], r); h = seg.ray_hit(Q[0], seg.ang(m[0]), B, r)
    return None if h is None else round(h["thB"], 1)


def p_direct(S, phi, sp, sc_, bp=0.0, bc=0.0):
    """bp、bc：這個場景學到的偏差（母球方向、撞擊後 A 的方向），bo17 邊跑邊更新；plan17 用 0。"""
    if phi is None: return 0.0
    ph = phi + bp + RNG.normal(0, sp, N_MC)
    ok, loc, side = push_geo(S, ph)
    thA = loc + bc + RNG.normal(0, sc_, N_MC)
    return float((ok & order_ok(S, U(thA), side)).mean())


def p_goal(S, thA, side, sg, bg=0.0):
    th = thA + bg + RNG.normal(0, sg, N_MC)
    return float(order_ok(S, U(th), side).mean())


def make_cands(sc):
    """候選（只有幾何和 10 / 模擬器的資訊，還沒算成功機率）。回傳 (S, cands, meta)。"""
    S = seg.scene(sc); r = S["r"]; up = lambda q: [q[0], seg.H - q[1]]
    sv = np.array([*up(S["C"]), *up(S["A"]), *up(S["B"]), r], np.float32); thA_u, thB_u = S["thA"], S["thB"]
    with torch.no_grad():
        la, lf = pol(sv[None], np.array([thA_u]), np.array([thB_u]))
    pr = torch.softmax(la[0], 0).numpy(); feas = float(torch.sigmoid(lf[0]))
    pv, pc, wA, wB = wm.outcome_table(sv)
    prop = set(np.argsort(-pr)[:K_PROP].tolist()) | set(np.where((pv > 0.5) & (pc[:, 0] > 0.5))[0].tolist())
    prop = np.array(sorted(prop))
    V, Cu, dA, dB = G.simulate_scene(sv[0:2], sv[2:4], sv[4:6], float(sv[6]))   # 只用提案的那幾格
    nz = NOISE[sc]; sg, sp, sco = nz["goal"]["sd"], nz["push"]["sd"], nz["coll"]["sd"]
    cands = []
    for j in prop:
        phi = float(j // N_DIST)
        ok, loc, side = push_geo(S, np.array([phi]))
        if not ok[0] or np.isnan(dA[j]): continue
        # 模擬器（y 向上）的 A 方向和幾何一致；不碰邊 / bank 用幾何判斷
        nA = U(np.array([loc[0]]))
        if not order_ok(S, nA, side)[0]: continue
        thA = float(loc[0])
        cands.append(dict(push=phi, dist=float(DISTS[j % N_DIST]), thA=round(thA, 1), side=float(side[0]),
                          thB_sim=None if np.isnan(dB[j]) else round(float(dB[j]), 1), sim_valid=bool(V[j]), sim_cush=int(Cu[j]),
                          policy_rank=int((pr > pr[j]).sum()), world_pred=bool(pv[j] > 0.5 and pc[j, 0] > 0.5)))
    # 同一個推的方向只留一個（距離不影響方向）
    uniq = {}
    for c in cands: uniq.setdefault(c["push"], c)
    cands = list(uniq.values())
    for c in cands:
        c["thB"] = thB_geo(S, c["thA"], c["side"])
        c["errA"] = round(abs(seg.sdiff(c["thA"], thA_u)), 1); c["errB"] = 180.0 if c["thB"] is None else round(abs(seg.sdiff(c["thB"], thB_u)), 1)
        c["physical"] = True
    out = dict(scene=sc, kind=S["kind"], goal_A=thA_u, goal_B=thB_u, feas_prob_10=round(feas, 3), n_prop=len(prop), n_valid=len(cands),
               noise=dict(goal=sg, push=sp, coll=sco), fallback=False)
    if not cands:
        # 最佳努力（pool8、pool1：母球直接撞 A 時，A 怎麼走都碰不到 B；07 / 16 的規劃是讓母球先碰畫面邊框，Goal Force 不會照演）
        #   17a：所有直接撞到 A 的推法（每 1°），選雜訊下成功機率最高的；
        #   17b：A 的方向不受物理限制（每 1°；15 的 g1_pool8 就是物理上推不出來的方向，使用者確認成功），開侖的側邊照 17a 選到的推法。
        out["fallback"] = True
        a = np.arange(0.0, 360.0); ok, loc, side = push_geo(S, a)
        for phi, l, sd in zip(a[ok], loc[ok], side[ok]):
            c = dict(push=float(phi), thA=round(float(l), 1), side=float(sd), physical=True)
            c["thB"] = thB_geo(S, c["thA"], c["side"])
            cands.append(c)
        sd0 = max(cands, key=lambda c: p_direct(S, c["push"], sp, sco))["side"] if cands else 1.0
        for th in np.arange(0.0, 360.0):
            if any(abs(seg.sdiff(th, c["thA"])) < 0.5 for c in cands): continue
            c = dict(push=None, thA=float(th), side=sd0, physical=False); c["thB"] = thB_geo(S, c["thA"], sd0)
            cands.append(c)
        for c in cands:
            c["errA"] = round(abs(seg.sdiff(c["thA"], thA_u)), 1); c["errB"] = 180.0 if c["thB"] is None else round(abs(seg.sdiff(c["thB"], thB_u)), 1)
        out["n_valid"] = 0
    return S, cands, out


def caption(sc, c, arm):
    S = seg.scene(sc)
    wA, wB = PH.nearest_word(c["thA"]), PH.nearest_word(c["thB"] if c["thB"] is not None else S["thB"])   # 碰不到 B 時 caption 用使用者的 B 方向
    return PH.caption_for(sc, wA, wB, wait=(arm == "goal"))


def plan(sc):
    S, cands, out = make_cands(sc)
    nz = NOISE[sc]; sg, sp, sco = nz["goal"]["sd"], nz["push"]["sd"], nz["coll"]["sd"]
    for c in cands:
        c["p_direct"] = p_direct(S, c["push"], sp, sco); c["p_goal"] = p_goal(S, c["thA"], c["side"], sg)
    for arm, key in (("direct", "p_direct"), ("goal", "p_goal")):
        if not cands: out[arm] = None; continue
        pm = max(c[key] for c in cands)
        pool = [c for c in cands if c[key] >= KEEP * pm] if pm > 0 else cands
        best = min(pool, key=lambda c: (max(c["errA"], c["errB"]), -c[key]))
        best = dict(best, p=best[key], p_max=pm, user_goal=bool(best["errA"] <= 15 and best["errB"] <= 15))
        best["caption"] = caption(sc, best, arm)
        out[arm] = best
    return out


def main():
    res = {sc: plan(sc) for sc in seg.ORDER}
    json.dump(res, open(os.path.join(HERE, "results", "plans17.json"), "w"), indent=1, ensure_ascii=False)
    L = ["# 17 第 2 步：規劃結果（10 + 09 + Goal Force 雜訊）\n",
         "| 場景 | 類型 | 使用者 θA / θB | 10 的可行機率 | 有效推法 | 17a 直接力：推 / A / B（誤差）/ 成功機率 | 17b 目標力：A / B（誤差）/ 成功機率 |",
         "|---|---|---|---|---|---|---|"]
    B = lambda x: "碰不到" if x["thB"] is None else f"{x['thB']:.0f}°"
    E = lambda x: "—" if x["thB"] is None else f"{x['errB']:.0f}"
    for sc, o in res.items():
        d, g = o["direct"], o["goal"]
        fd = "—" if not d else f"{'（最佳努力）' if o['fallback'] else ''}{d['push']:.0f}° / {d['thA']:.0f}° / {B(d)}（{d['errA']:.0f}, {E(d)}）/ {d['p']:.2f}{'' if d['user_goal'] else ' 替代'}"
        fg = "—" if not g else f"{'（最佳努力）' if o['fallback'] else ''}{g['thA']:.0f}° / {B(g)}（{g['errA']:.0f}, {E(g)}）/ {g['p']:.2f}{'' if g['user_goal'] else ' 替代'}"
        L.append(f"| {sc} | {o['kind']} | {o['goal_A']:.0f}° / {o['goal_B']:.0f}° | {o['feas_prob_10']} | {o['n_valid']} | {fd} | {fg} |")
    L.append("\n## caption\n")
    for sc, o in res.items():
        for arm in ("direct", "goal"):
            if o[arm]: L.append(f"- **{sc} {'17a 直接力' if arm == 'direct' else '17b 目標力'}**：{o[arm]['caption']}")
    open(os.path.join(HERE, "results", "plans17.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
