"""
學習式規劃器 → Goal Force 影片（2026-12-04，使用者：「每個場景都跑」→ 8 個場景 × 2 個推法 = 16 支）。
每個場景：
  1. 提案（學習式）：inverse model（ckpt/policy.pt）前 200 個推法 ∪ forward model（ckpt/world.pt）預測有效、
     依「預測方向誤差 + 15° × 預期碰邊次數」排序的前 200 個推法。
     （inverse model 是對「最少碰邊」的好推法集合訓練的；forward model 的 MPC 式提案補足其他區域）
  2. 驗證：只用模擬器檢查這些提案（有效、碰邊 ≤ 2）。
  3. 排序：max(errA, errB) + 15° × 碰邊次數（偏好不碰邊，因為 07 補跑發現模型不會照碰邊的規劃演）。
  4. 選 2 個推的方向至少差 2° 的推法，並避開之前跑過的方向（差 < 1° 的不選）：07 B2v2、B2naive、09 B2alt、B2orig。
     有效推法不夠時，先放寬「避開跑過的方向」；還不夠（pool1、pool3）就用最佳努力：
     提案中母球直接撞到 A 的推法（和母球 → A 的方向差 ≤ 30°），依 errA + errB（B 沒被撞時算 90°）+ 15° × 碰邊次數 排序。
力道 400、caption、圖片都和 07 的 B2v2 相同，只換推的方向。
輸出：data/<場景>_L<k>.csv、candidates.json
用法：goal-force/venv/bin/python twoGoal/experiments/10_learned_planner/videos/make_inputs.py
"""
import csv, json, os, sys
import numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); LP = os.path.dirname(HERE); EXP = os.path.dirname(LP); sys.path.insert(0, LP)
from models import Policy, WorldModel, adiff, DISTS, N_DIST  # noqa: E402
import gen_data as G  # noqa: E402

SCENES = ["pool1", "pool2", "pool3", "pool4", "pool5", "pool6b", "pool7", "pool8"]
K_PROP, N_PICK, MIN_SEP, CUSH_PEN = 200, 2, 2.0, 15.0
DONE = {"pool5": [96.0, 110.0], "pool6b": [140.0]}   # 09 跑過的方向

pol = Policy(); pol.load_state_dict(torch.load(os.path.join(LP, "ckpt", "policy.pt"))); pol.eval()
wm = WorldModel(); wm.load_state_dict(torch.load(os.path.join(LP, "ckpt", "world.pt"))); wm.eval()
summ = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
plans = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
naive = {n["scene"]: n["naive"] for n in json.load(open(os.path.join(EXP, "07_plan_v2", "naive_angles.json")))}
os.makedirs(os.path.join(HERE, "data", "images"), exist_ok=True)
import shutil  # noqa: E402  推論程式從 <CSV 所在資料夾>/images/ 讀圖片，找不到會直接略過（不報錯），所以把 07 的輸入圖片複製過來
for f in os.listdir(os.path.join(EXP, "07_plan_v2", "data", "images")):
    shutil.copy2(os.path.join(EXP, "07_plan_v2", "data", "images", f), os.path.join(HERE, "data", "images", f))
out = []
for sc in SCENES:
    p = plans[sc]; s = summ[f"{sc}_arrowA_goal"]; up = lambda q: [q[0], G.H - q[1]]
    sv = np.array([*up(s["C"]), *up(s["A"]), *up(s["B"]), p["r_px"]], np.float32)
    thA, thB = p["goal_A"], p["goal_B"]
    r0 = next(csv.DictReader(open(os.path.join(EXP, "07_plan_v2", "data", f"{sc}_B2v2.csv"))))
    done = [float(r0["projectile_force_angle"]), naive[sc]] + DONE.get(sc, [])
    with torch.no_grad():
        la, lf = pol(sv[None], np.array([thA]), np.array([thB]))
    pr = torch.softmax(la[0], 0).numpy(); prop_pol = np.argsort(-pr)[:K_PROP]
    pv, pc, wA, wB = wm.outcome_table(sv)
    wscore = np.where(pv > 0.5, np.maximum(adiff(wA, thA), adiff(wB, thB)) + CUSH_PEN * (pc @ np.arange(3)), 1e9)
    prop_wm = np.argsort(wscore, kind="stable")[:K_PROP]; prop_wm = prop_wm[wscore[prop_wm] < 1e9]
    sp, sw = set(prop_pol.tolist()), set(prop_wm.tolist())
    prop = np.array(sorted(sp | sw))
    V, Cu, dA, dB = G.simulate_scene(sv[0:2], sv[2:4], sv[4:6], float(sv[6]))   # 只讀提案的那幾格（= 對提案跑模擬器）
    ok = prop[V[prop]]
    score = np.maximum(adiff(dA[ok], thA), adiff(dB[ok], thB)) + CUSH_PEN * Cu[ok]
    order = ok[np.argsort(score, kind="stable")]
    # B 沒被撞時 Cu 記不到碰邊，所以最佳努力只收「直接撞 A」的推法（和母球 → A 的方向差 ≤ 30°）
    hitA = prop[~np.isnan(dA[prop]) & ~V[prop] & (adiff(prop // N_DIST, naive[sc]) <= 30)]
    sB = np.where(np.isnan(dB[hitA]), 90.0, adiff(np.nan_to_num(dB[hitA]), thB))
    order_be = hitA[np.argsort(adiff(dA[hitA], thA) + sB + CUSH_PEN * Cu[hitA], kind="stable")]
    picks = []
    for avoid_done, pool in ((True, order), (False, order), (True, order_be)):
        for j in pool:
            a = float(j // N_DIST)
            if any(adiff(a, q["push_angle"]) < MIN_SEP for q in picks) or (avoid_done and any(adiff(a, d) < 1.0 for d in done)):
                continue
            picks.append(dict(push_angle=a, push_dist=float(DISTS[j % N_DIST]), cushions=int(Cu[j]), policy_rank=int((pr > pr[j]).sum()),
                              sim_dirA=round(float(dA[j]), 1), sim_dirB=None if np.isnan(dB[j]) else round(float(dB[j]), 1), sim_valid=bool(V[j]),
                              errA=round(float(adiff(dA[j], thA)), 1), errB=None if np.isnan(dB[j]) else round(float(adiff(dB[j], thB)), 1),
                              source="+".join(n for n, S in (("policy", sp), ("world", sw)) if int(j) in S), new_angle=avoid_done))
            if len(picks) == N_PICK:
                break
        if len(picks) == N_PICK:
            break
    for k, q in enumerate(picks):
        r = dict(r0); r["projectile_force_angle"] = q["push_angle"]
        with open(os.path.join(HERE, "data", f"{sc}_L{k}.csv"), "w", newline="") as g:
            w = csv.DictWriter(g, fieldnames=list(r)); w.writeheader(); w.writerow(r)
    rec = dict(scene=sc, goal_A=thA, goal_B=thB, feas_prob=round(float(torch.sigmoid(lf[0])), 3), n_proposals=int(len(prop)),
               n_proposals_valid=int(len(ok)), done_angles=done, picks=picks)
    out.append(rec); print(json.dumps(rec, ensure_ascii=False))
json.dump(out, open(os.path.join(HERE, "candidates.json"), "w"), indent=1, ensure_ascii=False)
