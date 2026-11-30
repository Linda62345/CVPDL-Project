"""
先模擬、再生成：world model + 共同規劃器 → Goal Force 的 B1（精確目標力）與 B2（直接力）輸入。

座標：直接在模型看到的 832×480 影像上規劃（影像平面近似，y 向上）。
  - 這和之前所有實驗一致；斜角照片的透視誤差沒有校正（使用者 11/29 決定 baseline 不做 homography）。
  - 尺度：用照片裡的球半徑（px）換成真實球半徑，讓模擬的速度和阻力有合理單位。
  - 邊界：用畫面邊框當顆星（近似）；其他球不放進模擬（只模擬 C、A、B 三顆）。
目標：A、B 的箭頭方向沿用 dual_new_prompt（pool1–4 開侖、pool5–8 接力，都是使用者的設計）。
規劃：
  - 候選：母球方向 0.5° 一格 × 8 種力道 = 5760 個
  - 限制：母球第一個碰到的必須是 A；B 被撞前，優先不碰邊框，找不到解時才放寬到 1、2、3 次
  - 分數：兩個目標中較差的那個的餘裕（τ - 誤差），再取「方向 ±1° 鄰近推法」中的最小值（穩健性）
輸出：
  - B1：A 的目標力 = 規劃出的 A 實際受力方向；力道由 A 在影片時間內（81 幀 = 5.4 秒）滾動的距離換算
    （接力：算到 A 撞到 B 為止）
  - B2：母球的直接力 = 規劃出的推法；力道由母球到第一次碰撞的距離換算
  - 兩者的 caption 相同：由模擬出的碰撞順序和方向自動寫成
用法：goal-force/venv/bin/python twoGoal/experiments/05_plan_to_video/make_plan_inputs.py
"""
import csv, json, math, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)                   # twoGoal/experiments/
REPO = os.path.dirname(os.path.dirname(EXP))  # CVPDL-Project/
sys.path.insert(0, os.path.join(EXP, "01_baseline"))
sys.path.insert(0, os.path.join(EXP, "04_planner_sim"))
import make_inputs as mi                      # noqa: E402
from billiards2d import Sim, ang, adiff, R    # noqa: E402

TAU = 15.0
J_MIN = 0.05
ANGS = np.arange(0, 360, 0.5)
SPEEDS = np.array([0.15, 0.25, 0.35, 0.5, 0.65, 0.8, 1.0, 1.2])   # 畫面只有約 1 m 寬，速度不能太大
NB = 2                       # 穩健性：方向 ±NB 格（= ±1°）
VIDEO_SEC = 81 / 15          # 影片長度（秒）
W, H = mi.W, mi.H
DATA = os.path.join(HERE, "data"); PREV = os.path.join(HERE, "previews")
NAMES = ["pool1", "pool2", "pool3", "pool4", "pool5", "pool6b", "pool7", "pool8"]


def force_from_px(d):
    """把「光點要走的距離（px）」換成 Goal Force 的力道（30–400）：travel = W/8 + 3W/8·(F-30)/370 的反函數。"""
    F = 30 + 370 * (d - W / 8) / (3 * W / 8)
    return float(np.clip(F, 60, 300))


def caption_from_sim(sc, kind_sim, dirA, dirB):
    c, a, b = sc["names"]
    c_desc = sc.get("c_desc", f"the {c} ball" if c != "white" else "the white cue ball")
    strike = sc["strike"]
    first = f"{strike} {c_desc}" if strike.endswith("strikes") else strike
    cn = "cue ball" if c == "white" else f"{c} ball"
    a_id = sc.get("a_goal_desc", f"the {a} ball")
    if kind_sim == "chain":
        mid = f"The {cn} hits {a_id} first, and the {a} ball moves {mi.dir_word(dirA)} and hits the {b} ball, " \
              f"which moves {mi.dir_word(dirB)}."
    else:
        mid = f"The {cn} hits {a_id} first, and the {a} ball moves {mi.dir_word(dirA)}. " \
              f"Then the {cn} glances off and hits the {b} ball, which moves {mi.dir_word(dirB)}."
    s = f"{first} once. {mid} "
    if sc.get("extra"):
        s += sc["extra"] + " "
    return s + "The camera is static."


def plan_scene(name, summ, dn):
    sc = next(s for s in mi.SCENES if s["name"] == name)
    s = summ[f"{name}_arrowA_goal"]
    k = W / (s["crop_box"][2] - s["crop_box"][0])
    r_px = sc["r"] * k
    m_per_px = R / r_px
    to_m = lambda p: np.array([p[0], H - p[1]], float) * m_per_px          # 影像(y 向下) → 公尺(y 向上)
    pos = np.stack([to_m(s["C"]), to_m(s["A"]), to_m(s["B"])])
    sim = Sim(table=(W * m_per_px, H * m_per_px), r=R)
    thA, thB = dn["A_angle"], dn["B_angle"]
    A_ang, S_sp = np.meshgrid(ANGS, SPEEDS, indexing="ij")
    res = sim.run(pos, 0, A_ang.ravel(), S_sp.ravel())
    JA, JB = res["first_J"][:, 1], res["first_J"][:, 2]
    okhit = lambda J: np.linalg.norm(J, axis=-1) >= J_MIN
    errA = np.where(okhit(JA), adiff(ang(JA[:, 0], JA[:, 1]), thA), 180.0)
    errB = np.where(okhit(JB), adiff(ang(JB[:, 0], JB[:, 1]), thB), 180.0)
    # 限制：母球第一個碰到的是 A（A 被母球撞，而且比 B 早）；B 被撞前所有球最多碰 1 次顆星
    tA, tB = res["first_t"][:, 1], res["first_t"][:, 2]
    base_ok = (res["first_by"][:, 1] == 0) & (tA <= tB)
    for max_cush in (0, 1, 2, 3):    # 逐步放寬：B 被撞前，顆星總次數 ≤ 0 → 1 → 2 → 3（畫面邊框多半不是真的顆星，先試不碰邊）
        valid = base_ok & (res["first_cush"][:, 2] <= max_cush)
        if ((errA <= TAU) & (errB <= TAU) & valid).any():
            break
    margin = np.where(valid, np.minimum(TAU - errA, TAU - errB), -999.0).reshape(len(ANGS), len(SPEEDS))
    robust = margin.copy()
    for d in range(1, NB + 1):
        robust = np.minimum(robust, np.minimum(np.roll(margin, d, 0), np.roll(margin, -d, 0)))
    i_best = int(np.argmax(robust)); ia, isp = np.unravel_index(i_best, robust.shape)
    if robust[ia, isp] < 0:            # 沒有穩健解 → 退而求其次用單點最好的
        i_best = int(np.argmax(margin)); ia, isp = np.unravel_index(i_best, margin.shape)
    idx = ia * len(SPEEDS) + isp
    a, v = float(ANGS[ia]), float(SPEEDS[isp])
    n_both = int(((errA <= TAU) & (errB <= TAU) & valid).sum())
    one = sim.run(pos, 0, [a], [v], record_traj=True, traj_every=5)
    tr = one["traj"][:, 0] / m_per_px                                      # (T, 3, 2) px, y 向上
    dirA = float(ang(*one["first_J"][0, 1])) if okhit(one["first_J"][0, 1]) else thA
    dirB = float(ang(*one["first_J"][0, 2])) if okhit(one["first_J"][0, 2]) else thB
    kind_sim = "chain" if one["first_by"][0, 2] == 1 else "carom"
    # 力道：母球走到第一次碰撞的距離；A 從被撞到停下（或撞到 B）的距離
    tcA = one["first_t"][0, 1]; tcB = one["first_t"][0, 2]
    step = lambda t: min(int(round(t / sim.dt / 5)), len(tr) - 1) if np.isfinite(t) else len(tr) - 1
    d_cue = float(np.linalg.norm(tr[step(tcA), 0] - tr[0, 0]))
    t_end = tcA + VIDEO_SEC if kind_sim != "chain" else min(tcB, tcA + VIDEO_SEC)
    seg = tr[step(tcA):step(t_end) + 1, 1]
    d_A = float(np.sum(np.linalg.norm(np.diff(seg, axis=0), axis=-1))) if len(seg) > 1 else W / 8
    plan = dict(scene=name, user_kind=dn["kind"], sim_kind=kind_sim, goal_A=thA, goal_B=thB,
                push_angle=a, push_speed=v, errA=round(float(errA[idx]), 1), errB=round(float(errB[idx]), 1),
                both_ok=bool(errA[idx] <= TAU and errB[idx] <= TAU and valid[idx]),
                robust_margin=round(float(robust[ia, isp]), 1), max_cushions=max_cush, n_feasible=n_both, n_valid=int(valid.sum()),
                dirA=round(dirA, 1), dirB=round(dirB, 1), events=one["order"][0][:6],
                d_cue_px=round(d_cue, 1), d_A_px=round(d_A, 1),
                F_direct=round(force_from_px(d_cue), 1), F_goalA=round(force_from_px(d_A), 1),
                r_px=round(r_px, 1))
    return sc, s, plan, tr


def main():
    os.makedirs(os.path.join(DATA, "images"), exist_ok=True); os.makedirs(PREV, exist_ok=True)
    summ = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
    dns = {d["scene"]: d for d in json.load(open(os.path.join(EXP, "03_dual_new_prompt", "scenes_summary.json")))}
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
        fontb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    except OSError:
        font = fontb = ImageFont.load_default()
    plans = []
    for name in NAMES:
        sc, s, plan, tr = plan_scene(name, summ, dns[name])
        img = f"{name}.png"
        shutil.copy(os.path.join(EXP, "01_baseline", "data", "images", img), os.path.join(DATA, "images", img))
        cap = caption_from_sim(sc, plan["sim_kind"], plan["dirA"], plan["dirB"])
        plan["caption"] = cap
        C, A = s["C"], s["A"]
        base = dict(image=img, projectile_coordx=C[0], projectile_coordy=H - C[1], projectile_mass=-1,
                    target_coordx=A[0], target_coordy=H - A[1], target_mass=-1, width=W, height=H, caption=cap)
        b1 = dict(base, projectile_force_angle=-1.0, projectile_force_magnitude=-1.0,
                  target_indirect_force_angle=plan["dirA"], target_indirect_force_magnitude=plan["F_goalA"])
        b2 = dict(base, projectile_force_angle=plan["push_angle"], projectile_force_magnitude=plan["F_direct"],
                  target_indirect_force_angle=-1.0, target_indirect_force_magnitude=-1.0)
        cols = ["image", "projectile_force_angle", "projectile_force_magnitude", "projectile_coordx", "projectile_coordy",
                "projectile_mass", "target_indirect_force_angle", "target_indirect_force_magnitude", "target_coordx",
                "target_coordy", "target_mass", "width", "height", "caption"]
        for tag, row in (("B1", b1), ("B2", b2)):
            with open(os.path.join(DATA, f"{name}_{tag}.csv"), "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerow(row)
        # ---- 預覽：照片上疊模擬軌跡 + 目標箭頭 + B1/B2 的控制箭頭
        crop = Image.open(os.path.join(DATA, "images", img)).convert("RGB")
        pv = Image.new("RGB", (W, H + 150), "white"); pv.paste(crop, (0, 0)); d = ImageDraw.Draw(pv)
        P = lambda q: (q[0], H - q[1])
        for b, col in enumerate([(255, 255, 255), (0, 255, 0), (255, 160, 0)]):
            d.line([P(q) for q in tr[:, b]], fill=col, width=3)
        for p_, lab, col in [(s["C"], "C", (255, 255, 255)), (s["A"], "A", (0, 255, 0)), (s["B"], "B", (255, 160, 0))]:
            rr = plan["r_px"] + 4
            d.ellipse([p_[0] - rr, p_[1] - rr, p_[0] + rr, p_[1] + rr], outline=col, width=3)
            d.text((p_[0] + rr + 2, p_[1] - rr - 4), lab, fill=col, font=fontb, stroke_width=2, stroke_fill="black")
        mi.draw_dashed(d, tuple(s["A"]), plan["goal_A"], 80, (255, 255, 0))
        mi.draw_dashed(d, tuple(s["B"]), plan["goal_B"], 80, (255, 255, 0))
        mi.draw_arrow(d, tuple(s["C"]), plan["push_angle"], 70, (255, 0, 255))
        ok = "BOTH OK" if plan["both_ok"] else "no joint solution (best effort)"
        lines = [f"{name}: user design={plan['user_kind']}, planner found={plan['sim_kind']} | {ok} | errA {plan['errA']}° errB {plan['errB']}° | "
                 f"cushions<={plan['max_cushions']} | feasible pushes {plan['n_feasible']}",
                 f"B2 direct force on C: {plan['push_angle']:.1f}°, F={plan['F_direct']}   |   B1 goal force on A: {plan['dirA']:.1f}°, F={plan['F_goalA']}",
                 "magenta = planned push (B2); yellow dashed = user goals; lines = simulated paths (white C, green A, orange B)",
                 "caption: " + cap[:150], "         " + cap[150:300]]
        for i, ln in enumerate(lines):
            d.text((6, H + 6 + i * 27), ln, fill="black", font=font)
        pv.save(os.path.join(PREV, f"{name}_plan.jpg"), quality=90)
        plans.append(plan)
        print(name, {k: plan[k] for k in ("sim_kind", "both_ok", "max_cushions", "errA", "errB", "robust_margin", "n_feasible", "push_angle", "F_direct", "dirA", "F_goalA")}, flush=True)
    json.dump(plans, open(os.path.join(HERE, "plans.json"), "w"), indent=1, ensure_ascii=False)
    ims = [Image.open(os.path.join(PREV, f"{n}_plan.jpg")) for n in NAMES]
    w, h = ims[0].size
    sheet = Image.new("RGB", (w * 2, h * 4), "white")
    for i, im_ in enumerate(ims):
        sheet.paste(im_, ((i % 2) * w, (i // 2) * h))
    sheet.save(os.path.join(PREV, "all_plan.jpg"), quality=85)


if __name__ == "__main__":
    main()
