"""
E4 替代目標（research_plan_v5 貢獻 3）：使用者的雙目標一桿做不到時，找「離使用者箭頭最近、而且做得到」的目標。

做法（物理和限制都沿用 07_plan_v2：影片尺度的減速度、不碰邊、母球總路徑 ≤ 校準的上限）：
1. 對所有推法（方向 0–360° 每 0.5°、20 種推的距離）模擬，留下「母球先撞 A、A 比 B 先被撞、B 在影片內被撞、不碰邊、力道可表示」的推法。
2. 每個合格推法會讓 A、B 往某個 (dirA, dirB) 移動 → 這就是「做得到的目標組合」的集合。
3. 穩健性：推的方向差 ±1°（±2 格）時，A、B 的方向變化都要在 TAU 以內，才算可靠（影片模型不會完全照力的方向）。
4. 兩種替代目標：
   - keepA：A 的方向和使用者差 ≤ TAU（A 不改），找 B 改最少的；
   - joint：A、B 都可以改，最小化 max(A 改的角度, B 改的角度)。
5. 連一個合格推法都沒有時，診斷原因：放寬碰邊 / 拿掉力道上限 / 延長時間 / 不要求 A 比 B 先被撞，看哪一個放寬後就有解。
輸出：alt_goals.json、previews/<scene>_alt.jpg（黃虛線 = 使用者目標，青色 = 替代目標）、
      data/<scene>_B2alt.csv（替代目標用直接力 B2 生成，B2 是 07 唯一成功的條件）
用法：goal-force/venv/bin/python twoGoal/experiments/09_alt_goal/make_alt_goal.py
"""
import csv, json, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "07_plan_v2"))
import make_plan_v2_inputs as v2                 # noqa: E402  （import 時不會執行 main）
from make_plan_v2_inputs import mi, v1, Sim, ang, adiff, R  # noqa: E402

TAU = v2.TAU; ANGS = v2.ANGS; D_GRID = v2.D_GRID; W, H = v2.W, v2.H
VIDEO_SEC = v2.VIDEO_SEC; NB = 2
DATA = os.path.join(HERE, "data"); PREV = os.path.join(HERE, "previews")


def simulate(name, summ, decel_scale=1.0, t_max=None):
    sc = next(s for s in mi.SCENES if s["name"] == name)
    s = summ[f"{name}_arrowA_goal"]
    r_px = sc["r"] * W / (s["crop_box"][2] - s["crop_box"][0]); m_per_px = R / r_px
    to_m = lambda p: np.array([p[0], H - p[1]], float) * m_per_px
    pos = np.stack([to_m(s["C"]), to_m(s["A"]), to_m(s["B"])])
    dec = v2.DECEL_PX * m_per_px * decel_scale
    T = VIDEO_SEC if t_max is None else t_max
    sim = Sim(table=(W * m_per_px, H * m_per_px), r=R, decel=dec, t_max=T + 1)
    sp = np.sqrt(2 * dec * D_GRID * m_per_px)
    A_ang, S_sp = np.meshgrid(ANGS, sp, indexing="ij")
    v0 = S_sp.ravel(); res = sim.run(pos, 0, A_ang.ravel(), v0)
    JA, JB = res["first_J"][:, 1], res["first_J"][:, 2]
    hit = lambda J: np.linalg.norm(J, axis=-1) >= v2.J_MIN
    dirA = np.where(hit(JA), ang(JA[:, 0], JA[:, 1]), np.nan); dirB = np.where(hit(JB), ang(JB[:, 0], JB[:, 1]), np.nan)
    tA, tB = res["first_t"][:, 1], res["first_t"][:, 2]
    tA_f = np.where(np.isfinite(tA), tA, 0.0)
    # 母球總路徑（同 07）
    vA = np.linalg.norm(JA, axis=-1); v_at = np.maximum(v0 - dec * tA_f, 0)
    v_after = np.sqrt(np.maximum(v_at ** 2 - vA ** 2, 0)); t_after = np.minimum(v_after / dec, np.maximum(T - tA_f, 0))
    d_cue = ((v0 * tA_f - 0.5 * dec * tA_f ** 2) + v_after * t_after - 0.5 * dec * t_after ** 2) / m_per_px
    return dict(sc=sc, s=s, r_px=r_px, m_per_px=m_per_px, pos=pos, sim=sim, sp=sp, res=res, dirA=dirA, dirB=dirB,
                tA=tA, tB=tB, tA_f=tA_f, d_cue=d_cue, T=T, hitA=hit(JA), hitB=hit(JB))


def valid_mask(S, cush=True, force=True, order=True):
    r = S["res"]
    ok = (r["first_by"][:, 1] == 0) & S["hitA"] & S["hitB"] & (S["tB"] <= S["T"])
    if order:
        ok &= S["tA"] <= S["tB"]
    if cush:
        ok &= r["first_cush"][:, 2] <= 0
    if force:
        ok &= S["d_cue"] <= v2.px_range("direct")[1]
    return ok


def robust_mask(S, ok):
    """推的方向 ±1°（±NB 格）時，A、B 的方向都仍然合格、而且變化 ≤ TAU。"""
    shp = (len(ANGS), len(D_GRID))
    okg = ok.reshape(shp); dA = np.nan_to_num(S["dirA"]).reshape(shp); dB = np.nan_to_num(S["dirB"]).reshape(shp)
    rob = okg.copy()
    for d in list(range(1, NB + 1)) + list(range(-NB, 0)):
        rob &= np.roll(okg, d, 0) & (adiff(np.roll(dA, d, 0), dA) <= TAU) & (adiff(np.roll(dB, d, 0), dB) <= TAU)
    return rob.ravel()


def pick(S, ok, thA, thB, mode):
    eA = np.where(ok, adiff(np.nan_to_num(S["dirA"]), thA), 999.0); eB = np.where(ok, adiff(np.nan_to_num(S["dirB"]), thB), 999.0)
    if mode == "keepA":
        cost = np.where(eA <= TAU, eB, 999.0)
    else:
        cost = np.maximum(eA, eB)
    cost = cost + 0.01 * (eA + eB) + 0.05 * S["tA_f"]   # 同分時：總改變量小、A 早被撞
    i = int(np.argmin(cost))
    return (i, float(eA[i]), float(eB[i])) if cost[i] < 999 else None


def diagnose(name, summ):
    """沒有任何合格推法時，看放寬哪個條件就有解。"""
    out = {}
    S = simulate(name, summ)
    out["no_cushion_no_forcecap"] = int(valid_mask(S, force=False).sum())
    out["allow_cushion"] = int(valid_mask(S, cush=False).sum())
    out["any_order"] = int(valid_mask(S, order=False).sum())
    out["A_hit_first_by_cue"] = int(((S["res"]["first_by"][:, 1] == 0) & S["hitA"]).sum())
    S2 = simulate(name, summ, t_max=3 * VIDEO_SEC)
    out["3x_longer_video"] = int(valid_mask(S2).sum())
    return out


def plan_for(S, i, thA, thB):
    a = float(ANGS[i // len(D_GRID)]); v = float(S["sp"][i % len(D_GRID)])
    one = S["sim"].run(S["pos"], 0, [a], [v], record_traj=True, traj_every=5)
    kind = "chain" if one["first_by"][0, 2] == 1 else "carom"
    return dict(push_angle=a, push_speed=v, push_dist_px=float(D_GRID[i % len(D_GRID)]), sim_kind=kind,
                alt_A=round(float(S["dirA"][i]), 1), alt_B=round(float(S["dirB"][i]), 1),
                dA=round(float(adiff(S["dirA"][i], thA)), 1), dB=round(float(adiff(S["dirB"][i], thB)), 1),
                tA_s=round(float(S["tA"][i]), 3), tB_s=round(float(S["tB"][i]), 3),
                d_cue_px=round(float(S["d_cue"][i]), 1), F_direct=round(v2.force_from_px(float(S["d_cue"][i]), "direct"), 1)), \
        one["traj"][:, 0] / S["m_per_px"]


def main():
    os.makedirs(os.path.join(DATA, "images"), exist_ok=True); os.makedirs(PREV, exist_ok=True)
    summ = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
    dns = {d["scene"]: d for d in json.load(open(os.path.join(EXP, "03_dual_new_prompt", "scenes_summary.json")))}
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
        fontb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    except OSError:
        font = fontb = ImageFont.load_default()
    cols = ["image", "projectile_force_angle", "projectile_force_magnitude", "projectile_coordx", "projectile_coordy",
            "projectile_mass", "target_indirect_force_angle", "target_indirect_force_magnitude", "target_coordx",
            "target_coordy", "target_mass", "width", "height", "caption"]
    out = []
    for name in v2.NAMES:
        thA, thB = dns[name]["A_angle"], dns[name]["B_angle"]
        S = simulate(name, summ); ok = valid_mask(S); rob = robust_mask(S, ok)
        # 使用者的原始目標在模擬裡做不做得到（同 07：A、B 都在 TAU 內）
        eA = adiff(np.nan_to_num(S["dirA"]), thA); eB = adiff(np.nan_to_num(S["dirB"]), thB)
        rec = dict(scene=name, user_kind=dns[name]["kind"], goal_A=thA, goal_B=thB,
                   n_valid=int(ok.sum()), n_robust=int(rob.sum()),
                   user_feasible=bool((ok & (eA <= TAU) & (eB <= TAU)).any()))
        # 做得到的 (dirA, dirB) 集合，給圖用
        rec["feasible_set"] = [[round(float(x), 1), round(float(y), 1)] for x, y in zip(S["dirA"][rob], S["dirB"][rob])][::7]
        if not ok.any():
            rec["diagnosis"] = diagnose(name, summ)
        tr_best = None
        for mode in ("keepA", "joint"):
            for pool_name, pool in (("robust", rob), ("any", ok)):
                p = pick(S, pool, thA, thB, mode)
                if p:
                    pl, tr = plan_for(S, p[0], thA, thB); pl["pool"] = pool_name
                    rec[mode] = pl
                    if mode == "joint" or tr_best is None:
                        tr_best = (pl, tr) if (mode == "joint" or "joint" not in rec) else tr_best
                    break
        # 生成用：優先 keepA（使用者的 A 不變），keepA 的 B 改太多（> 60°）時用 joint
        gen = None
        if "keepA" in rec and (rec["keepA"]["dB"] <= 60 or "joint" not in rec):
            gen = "keepA"
        elif "joint" in rec:
            gen = "joint"
        rec["generate"] = gen
        sc, s = S["sc"], S["s"]
        if gen and not rec["user_feasible"]:
            pl = rec[gen]
            p = pick(S, rob if pl["pool"] == "robust" else ok, thA, thB, gen)
            _, tr = plan_for(S, p[0], thA, thB)
            img = f"{name}.png"; shutil.copy(os.path.join(EXP, "01_baseline", "data", "images", img), os.path.join(DATA, "images", img))
            cap = v1.caption_from_sim(sc, pl["sim_kind"], pl["alt_A"], pl["alt_B"]); pl["caption"] = cap
            C, A = s["C"], s["A"]
            row = dict(image=img, projectile_coordx=C[0], projectile_coordy=H - C[1], projectile_mass=-1,
                       target_coordx=A[0], target_coordy=H - A[1], target_mass=-1, width=W, height=H, caption=cap,
                       projectile_force_angle=pl["push_angle"], projectile_force_magnitude=pl["F_direct"],
                       target_indirect_force_angle=-1.0, target_indirect_force_magnitude=-1.0)
            with open(os.path.join(DATA, f"{name}_B2alt.csv"), "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerow(row)
        else:
            tr = None
        # 預覽圖
        im = Image.open(os.path.join(EXP, "01_baseline", "data", "images", f"{name}.png")).convert("RGB")
        pv = Image.new("RGB", (W, H + 120), "white"); pv.paste(im, (0, 0)); d = ImageDraw.Draw(pv)
        P = lambda q: (q[0], H - q[1])
        if tr is not None:
            for b, col in enumerate([(255, 255, 255), (0, 255, 0), (255, 160, 0)]):
                d.line([P(q) for q in tr[:, b]], fill=col, width=3)
        for p_, lab, col in [(s["C"], "C", (255, 255, 255)), (s["A"], "A", (0, 255, 0)), (s["B"], "B", (255, 160, 0))]:
            rr = S["r_px"] + 4
            d.ellipse([p_[0] - rr, p_[1] - rr, p_[0] + rr, p_[1] + rr], outline=col, width=3)
            d.text((p_[0] + rr + 2, p_[1] - rr - 4), lab, fill=col, font=fontb, stroke_width=2, stroke_fill="black")
        mi.draw_dashed(d, tuple(s["A"]), thA, 80, (255, 255, 0)); mi.draw_dashed(d, tuple(s["B"]), thB, 80, (255, 255, 0))
        lines = [f"{name}: user goal A {thA:.1f} B {thB:.1f} | feasible as given: {rec['user_feasible']} | valid pushes {rec['n_valid']}, robust {rec['n_robust']}"]
        if gen:
            pl = rec[gen]
            mi.draw_arrow(d, tuple(s["A"]), pl["alt_A"], 90, (0, 255, 255)); mi.draw_arrow(d, tuple(s["B"]), pl["alt_B"], 90, (0, 255, 255))
            mi.draw_arrow(d, tuple(s["C"]), pl["push_angle"], 70, (255, 0, 255))
            for m in ("keepA", "joint"):
                if m in rec:
                    q = rec[m]
                    lines.append(f"{m}: A {q['alt_A']} (change {q['dA']}), B {q['alt_B']} (change {q['dB']}) | {q['sim_kind']} | push {q['push_angle']} F={q['F_direct']} [{q['pool']}]")
            lines.append(f"generate: {gen} (cyan arrows)")
        else:
            lines.append(f"no one-shot solution. diagnosis: {rec.get('diagnosis')}")
        for i, ln in enumerate(lines):
            d.text((6, H + 6 + i * 26), ln, fill="black", font=font)
        pv.save(os.path.join(PREV, f"{name}_alt.jpg"), quality=90)
        out.append(rec)
        print(json.dumps({k: v for k, v in rec.items() if k != "feasible_set"}, ensure_ascii=False), flush=True)
    json.dump(out, open(os.path.join(HERE, "alt_goals.json"), "w"), indent=1, ensure_ascii=False)
    ims = [Image.open(os.path.join(PREV, f"{n}_alt.jpg")) for n in v2.NAMES]
    w, h = ims[0].size; sheet = Image.new("RGB", (w * 2, h * 4), "white")
    for i, im_ in enumerate(ims):
        sheet.paste(im_, ((i % 2) * w, (i // 2) * h))
    sheet.save(os.path.join(PREV, "all_alt.jpg"), quality=85)


if __name__ == "__main__":
    main()
