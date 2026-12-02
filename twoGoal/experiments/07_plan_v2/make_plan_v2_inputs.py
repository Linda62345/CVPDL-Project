"""
規劃器 v2（research_plan_v4 第 1 步）：在 05 的共同規劃上，加入「力道可表示」的限制。

和 05_plan_to_video 的差別
1. 力道範圍：Goal Force 的力道 30–400 只能表示光點在整支影片裡走 W/8–W/2（104–416 px）。
   光點代表「整支影片的總位移」，所以：
   - B2 用母球在影片內的總路徑（撞 A 之前 + 撞 A 之後繼續滾），B1 用 A 被撞後的移動距離（接力算到撞 B 為止）；
   - 上限是硬限制：距離超過 416 px 的推法不接受（不再硬切到 300 或 400）；
   - 下限不是限制：距離不到 104 px 就用最小力道 30（球在途中被擋住就會停下）。
   有 06_force_calibration/results/calib.json 時，改用校準曲線（模型實際讓球走多遠）來換算和判斷範圍。
2. 時間：A 的光點從第 0 幀開始動，所以優先選「A 被撞得早」的推法（tA 越小越好，同分時比較）。
3. 碰邊：**不允許**。照片的邊框不是桌邊（例如 05 的 pool2 讓母球往後打、撞畫面下緣反彈，影片不可能照演）。
   找不到不碰邊的解時，標成 infeasible（這組目標一桿做不到），不產生影片輸入。
4. 物理尺度改成「影片裡的球速」：減速度用 px/s²（DECEL_PX），優先讀校準結果（calib.json 的 decel_px），
   沒有時用暫定值：一顆球 5.4 秒內滑行 416 px 剛好停下 → 2·416/5.4² ≈ 28.5 px/s²。
   候選推法用「母球打算滑行的距離」80–1500 px（20 種，等比）換算初速 v = sqrt(2·a·d)。
   （05 用的是真實桌面的阻力，球在 5.4 秒內會滾過好幾個畫面寬，影片模型不可能照演。）
距離的算法：等減速下，速度 v、時間 t 的移動距離 = v·t − ½·a·t²（碰邊時只是方向改變，速度大小只因阻力和碰邊損失減少，這裡忽略碰邊損失）。
另外輸出 B1-delay 用的 target_start_frame（A 被撞的那一幀），給 08_delayed_goal 使用。
用法：goal-force/venv/bin/python twoGoal/experiments/07_plan_v2/make_plan_v2_inputs.py
"""
import csv, json, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "01_baseline"))
sys.path.insert(0, os.path.join(EXP, "04_planner_sim"))
sys.path.insert(0, os.path.join(EXP, "05_plan_to_video"))
import make_inputs as mi                       # noqa: E402
from billiards2d import Sim, ang, adiff, R     # noqa: E402
import make_plan_inputs as v1                  # noqa: E402  沿用 05 的 caption 寫法

TAU = 15.0
J_MIN = 0.05
ANGS = np.arange(0, 360, 0.5)
D_GRID = np.round(np.geomspace(80, 1500, 20), 1)   # 母球打算滑行的距離（px）；> 416 的只有在力道限制下無解時才會被選
NB = 2
FPS = 15
N_FRAMES = 81
VIDEO_SEC = N_FRAMES / FPS
W, H = mi.W, mi.H
D_MIN, D_MAX = W / 8, W / 2          # 光點能表示的移動距離（px）
DATA = os.path.join(HERE, "data"); PREV = os.path.join(HERE, "previews")
NAMES = v1.NAMES
CALIB = os.path.join(EXP, "06_force_calibration", "results", "calib.json")
# 2026-12-03 使用者：「不碰邊不一定要規定，可以看看模型能不能自己判斷是不是牆壁」、「每個場景都要跑」
#   → 先找不碰邊的解，沒有才允許 B 被撞之前碰邊 1、2 次（畫面邊框當桌邊）；
#     做不到的場景也輸出最佳努力的 CSV（plans.json 的 both_ok=False）。
#   設 NO_CUSHION=1 可回到 v2 原本的規則（只允許 0 次、只輸出可行場景）。
CUSH_LEVELS = (0,) if os.environ.get("NO_CUSHION") == "1" else (0, 1, 2)
ALL_SCENES = os.environ.get("NO_CUSHION") != "1"


def load_calib():
    """校準結果（06_force_calibration/results/calib.json）。
    2026-12-02 校準發現：力道和影片中的移動距離**不是單調關係**（力道 30 和 200，母球都走約 470–510 px），
    所以不拿曲線內插力道，力道仍用光點公式換算；只用兩個量：
      - decel_px：影片中球的減速度（px/s²），讓規劃器的物理尺度對上影片；
      - direct 的最大移動距離，當作母球總路徑的上限。"""
    if os.path.exists(CALIB):
        c = json.load(open(CALIB))
        return {"direct_max": float(max(c["direct"]["px"]))} if "direct" in c else {}
    return {}


CAL = load_calib()
_c = json.load(open(CALIB)) if os.path.exists(CALIB) else {}
DECEL_PX = float(_c.get("decel_px", 2 * (W / 2) / VIDEO_SEC ** 2))


def px_range(kind):
    if kind == "direct" and "direct_max" in CAL:
        return 0.0, CAL["direct_max"]
    return D_MIN, D_MAX


def force_from_px(d, kind):
    """距離（px）→ 力道。有校準曲線就內插，否則用光點公式（travel = W/8 + 3W/8·(F-30)/370）的反函數。"""
    return float(np.clip(30 + 370 * (d - W / 8) / (3 * W / 8), 30, 400))


def plan_scene(name, summ, dn):
    sc = next(s for s in mi.SCENES if s["name"] == name)
    s = summ[f"{name}_arrowA_goal"]
    k = W / (s["crop_box"][2] - s["crop_box"][0])
    r_px = sc["r"] * k
    m_per_px = R / r_px
    to_m = lambda p: np.array([p[0], H - p[1]], float) * m_per_px
    pos = np.stack([to_m(s["C"]), to_m(s["A"]), to_m(s["B"])])
    dec_m = DECEL_PX * m_per_px
    sim = Sim(table=(W * m_per_px, H * m_per_px), r=R, decel=dec_m, t_max=VIDEO_SEC + 1)
    SPEEDS = np.sqrt(2 * dec_m * D_GRID * m_per_px)
    thA, thB = dn["A_angle"], dn["B_angle"]
    A_ang, S_sp = np.meshgrid(ANGS, SPEEDS, indexing="ij")
    v0 = S_sp.ravel()
    res = sim.run(pos, 0, A_ang.ravel(), v0)
    JA, JB = res["first_J"][:, 1], res["first_J"][:, 2]
    okhit = lambda J: np.linalg.norm(J, axis=-1) >= J_MIN
    errA = np.where(okhit(JA), adiff(ang(JA[:, 0], JA[:, 1]), thA), 180.0)
    errB = np.where(okhit(JB), adiff(ang(JB[:, 0], JB[:, 1]), thB), 180.0)
    tA, tB = res["first_t"][:, 1], res["first_t"][:, 2]
    base_ok = (res["first_by"][:, 1] == 0) & (tA <= tB) & (tB <= VIDEO_SEC)
    # ---- 距離（px）：母球到撞 A；A 從被撞到停下 / 撞到 B / 影片結束
    dec = sim.decel
    tA_f = np.where(np.isfinite(tA), tA, 0.0)
    d_cue_toA = (v0 * tA_f - 0.5 * dec * tA_f ** 2) / m_per_px
    vA = np.linalg.norm(JA, axis=-1)
    # 母球撞 A 之後的速度（等質量、近似彈性：動能守恆 → v' = sqrt(v² − vA²)），之後繼續滾到停或影片結束
    v_at = np.maximum(v0 - dec * tA_f, 0)
    v_after = np.sqrt(np.maximum(v_at ** 2 - vA ** 2, 0))
    t_after = np.minimum(v_after / dec, np.maximum(VIDEO_SEC - tA_f, 0))
    d_cue = d_cue_toA + (v_after * t_after - 0.5 * dec * t_after ** 2) / m_per_px
    chain = res["first_by"][:, 2] == 1
    t_stopA = vA / dec
    t_moveA = np.minimum(t_stopA, np.maximum(VIDEO_SEC - tA_f, 0))
    t_moveA = np.where(chain & np.isfinite(tB), np.minimum(t_moveA, tB - tA_f), t_moveA)
    d_A = (vA * t_moveA - 0.5 * dec * t_moveA ** 2) / m_per_px
    lo_d, hi_d = px_range("direct"); lo_g, hi_g = px_range("goal")
    force_ok = (d_cue <= hi_d) & (d_A <= hi_g)
    both = (errA <= TAU) & (errB <= TAU)
    chosen = None
    for use_force in (True, False):           # 力道限制優先；真的沒有解才拿掉
        for max_cush in CUSH_LEVELS:
            valid = base_ok & (res["first_cush"][:, 2] <= max_cush) & (force_ok if use_force else True)
            if (both & valid).any():
                chosen = (use_force, max_cush); break
        if chosen:
            break
    if chosen is None:
        chosen = (False, CUSH_LEVELS[-1]); valid = base_ok & (res["first_cush"][:, 2] <= CUSH_LEVELS[-1])
    margin = np.where(valid, np.minimum(TAU - errA, TAU - errB), -999.0).reshape(len(ANGS), len(SPEEDS))
    robust = margin.copy()
    for d in range(1, NB + 1):
        robust = np.minimum(robust, np.minimum(np.roll(margin, d, 0), np.roll(margin, -d, 0)))
    # 分數：穩健餘裕（取到 1° 解析度）為主，A 越早被撞越好為輔
    score = np.where(robust >= 0, np.round(robust) - 0.5 * tA_f.reshape(robust.shape), -1e9)
    if (robust >= 0).any():
        ia, isp = np.unravel_index(int(np.argmax(score)), score.shape)
    else:
        sc2 = np.where(margin > -999, margin - 0.5 * tA_f.reshape(margin.shape), -1e9)
        ia, isp = np.unravel_index(int(np.argmax(sc2)), sc2.shape)
    idx = ia * len(SPEEDS) + isp
    a, v = float(ANGS[ia]), float(SPEEDS[isp])
    one = sim.run(pos, 0, [a], [v], record_traj=True, traj_every=5)
    tr = one["traj"][:, 0] / m_per_px
    dirA = float(ang(*one["first_J"][0, 1])) if okhit(one["first_J"][0, 1]) else thA
    dirB = float(ang(*one["first_J"][0, 2])) if okhit(one["first_J"][0, 2]) else thB
    kind_sim = "chain" if one["first_by"][0, 2] == 1 else "carom"
    plan = dict(scene=name, user_kind=dn["kind"], sim_kind=kind_sim, goal_A=thA, goal_B=thB,
                push_angle=a, push_speed=v, errA=round(float(errA[idx]), 1), errB=round(float(errB[idx]), 1),
                both_ok=bool(both[idx] and valid[idx]), force_constraint=chosen[0], max_cushions=chosen[1],
                robust_margin=round(float(robust[ia, isp]), 1),
                n_feasible=int((both & valid).sum()), n_force_ok=int((both & base_ok & force_ok).sum()),
                dirA=round(dirA, 1), dirB=round(dirB, 1), events=one["order"][0][:6],
                tA_s=round(float(tA_f[idx]), 3), tB_s=round(float(tB[idx]), 3) if np.isfinite(tB[idx]) else None,
                target_start_frame=int(min(round(float(tA_f[idx]) * FPS), N_FRAMES - 2)),
                d_cue_toA_px=round(float(d_cue_toA[idx]), 1), d_cue_px=round(float(d_cue[idx]), 1), d_A_px=round(float(d_A[idx]), 1),
                F_direct=round(force_from_px(float(d_cue[idx]), "direct"), 1),
                F_goalA=round(force_from_px(float(d_A[idx]), "goal"), 1),
                calibrated=bool(CAL), decel_px=round(DECEL_PX, 2), push_dist_px=round(float(D_GRID[isp]), 1), r_px=round(r_px, 1))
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
    cols = ["image", "projectile_force_angle", "projectile_force_magnitude", "projectile_coordx", "projectile_coordy",
            "projectile_mass", "target_indirect_force_angle", "target_indirect_force_magnitude", "target_coordx",
            "target_coordy", "target_mass", "width", "height", "caption"]
    plans = []
    for name in NAMES:
        sc, s, plan, tr = plan_scene(name, summ, dns[name])
        img = f"{name}.png"
        shutil.copy(os.path.join(EXP, "01_baseline", "data", "images", img), os.path.join(DATA, "images", img))
        cap = v1.caption_from_sim(sc, plan["sim_kind"], plan["dirA"], plan["dirB"])
        plan["caption"] = cap
        C, A = s["C"], s["A"]
        base = dict(image=img, projectile_coordx=C[0], projectile_coordy=H - C[1], projectile_mass=-1,
                    target_coordx=A[0], target_coordy=H - A[1], target_mass=-1, width=W, height=H, caption=cap)
        b1 = dict(base, projectile_force_angle=-1.0, projectile_force_magnitude=-1.0,
                  target_indirect_force_angle=plan["dirA"], target_indirect_force_magnitude=plan["F_goalA"])
        b2 = dict(base, projectile_force_angle=plan["push_angle"], projectile_force_magnitude=plan["F_direct"],
                  target_indirect_force_angle=-1.0, target_indirect_force_magnitude=-1.0)
        b1d = dict(b1, target_start_frame=plan["target_start_frame"])
        for tag, row, cc in ((("B1v2", b1, cols), ("B2v2", b2, cols), ("B1delay", b1d, cols + ["target_start_frame"])) if (plan["both_ok"] or ALL_SCENES) else ()):
            with open(os.path.join(DATA, f"{name}_{tag}.csv"), "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=cc); wr.writeheader(); wr.writerow(row)
        # 預覽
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
        lines = [f"{name} v2: {plan['sim_kind']} | {ok} | errA {plan['errA']} errB {plan['errB']} | cushions<={plan['max_cushions']} | "
                 f"force-in-range {plan['force_constraint']} ({plan['n_force_ok']} pushes)",
                 f"B2: push {plan['push_angle']:.1f} deg F={plan['F_direct']} (cue travels {plan['d_cue_px']} px) | "
                 f"B1: A {plan['dirA']:.1f} deg F={plan['F_goalA']} (A travels {plan['d_A_px']} px)",
                 f"A hit at t={plan['tA_s']} s (frame {plan['target_start_frame']}), B hit at t={plan['tB_s']} s | calibrated={plan['calibrated']}",
                 "caption: " + cap[:150], "         " + cap[150:300]]
        for i, ln in enumerate(lines):
            d.text((6, H + 6 + i * 27), ln, fill="black", font=font)
        pv.save(os.path.join(PREV, f"{name}_plan.jpg"), quality=90)
        plans.append(plan)
        print(name, {k: plan[k] for k in ("sim_kind", "both_ok", "force_constraint", "max_cushions", "n_force_ok", "errA", "errB",
                                           "push_angle", "push_speed", "d_cue_px", "F_direct", "d_A_px", "F_goalA", "tA_s")}, flush=True)
    json.dump(plans, open(os.path.join(HERE, "plans.json"), "w"), indent=1, ensure_ascii=False)
    ims = [Image.open(os.path.join(PREV, f"{n}_plan.jpg")) for n in NAMES]
    w, h = ims[0].size
    sheet = Image.new("RGB", (w * 2, h * 4), "white")
    for i, im_ in enumerate(ims):
        sheet.paste(im_, ((i % 2) * w, (i // 2) * h))
    sheet.save(os.path.join(PREV, "all_plan.jpg"), quality=85)


if __name__ == "__main__":
    main()
