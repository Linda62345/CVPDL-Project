"""
評估學習式規劃器，和 07 的窮舉搜尋比較。全部用「真的模擬器」檢查推法到底對不對。

方法
  search   ：模擬 3600 種推法，挑好推法（07 的做法；在模擬器裡是標準答案）
  policy@1 ：inverse model 機率最高的推法（不跑模擬器）
  world    ：在 forward model 上評估 3600 種推法，挑預測最好的（不跑模擬器）
  hybrid@k ：inverse model 提出前 k 個推法 → 只用模擬器驗證這 k 個，選對的那個（k = 20）
指標
  可行判斷：做不做得到的判斷準確率、AUC（search 是標準答案）
  成功率  ：做得到的查詢中，選出的推法在真的模擬器裡 A、B 都在 15° 以內（碰邊 ≤ 2）
  時間    ：每個查詢的 CPU 時間
另外：8 個真實場景（使用者的箭頭），和 07 規劃器的結果對照。
輸出：results/eval.json、results/eval.md
用法：goal-force/venv/bin/python twoGoal/experiments/10_learned_planner/evaluate.py
"""
import json, os, sys, time
import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
from models import WorldModel, Policy, adiff, good_set, DISTS, N_DIST  # noqa: E402
from train import load  # noqa: E402
import gen_data as G  # noqa: E402

TAU = 15.0
K_HYB = 20
K_SWEEP = (1, 5, 10, 20, 50)


def auc(score, label):
    score, label = np.asarray(score, float), np.asarray(label, bool)
    order = np.argsort(score); ranks = np.empty(len(score)); ranks[order] = np.arange(1, len(score) + 1)
    npos, nneg = label.sum(), (~label).sum()
    return float((ranks[label].sum() - npos * (npos + 1) / 2) / max(npos * nneg, 1))


def ok_set(valid, dA, dB, thA, thB):
    return valid & (adiff(dA, thA) <= TAU) & (adiff(dB, thB) <= TAU)


def world_plan(tab, thA, thB):
    pv, pc, dA, dB = tab
    eA, eB = adiff(dA, thA), adiff(dB, thB)
    inside = (eA <= TAU) & (eB <= TAU)
    score = np.where(inside, pv - 0.1 * pc[:, 1] - 0.2 * pc[:, 2] - (eA + eB) / 180 * 0.2, -1)
    j = int(np.argmax(score))
    return j, float(pv[j] if inside[j] else 0.0)


def sim_subset(s, js):
    """只模擬選出來的幾個推法（hybrid 用）。"""
    a, d = (js // N_DIST).astype(float), DISTS[js % N_DIST]
    sim = G.Sim(table=(G.W, G.H), r=float(s[6]), decel=G.DECEL, t_max=G.VIDEO_SEC + 0.5)
    res = sim.run(np.array([s[0:2], s[2:4], s[4:6]], float), 0, a, np.sqrt(2 * G.DECEL * d))
    jmin = 0.05 * s[6] / G.R
    JA, JB = res["first_J"][:, 1], res["first_J"][:, 2]
    hA = np.linalg.norm(JA, axis=-1) >= jmin; hB = np.linalg.norm(JB, axis=-1) >= jmin
    tA, tB = res["first_t"][:, 1], res["first_t"][:, 2]
    v = (res["first_by"][:, 1] == 0) & hA & hB & (tA <= tB) & (tB <= G.VIDEO_SEC) & (res["first_cush"][:, 2] <= 2)
    return v, G.ang(JA[:, 0], JA[:, 1]), G.ang(JB[:, 0], JB[:, 1])


def main():
    torch.set_num_threads(10); rng = np.random.default_rng(123)
    wm, pol = WorldModel(), Policy()
    wm.load_state_dict(torch.load(os.path.join(HERE, "ckpt", "world.pt"))); pol.load_state_dict(torch.load(os.path.join(HERE, "ckpt", "policy.pt")))
    wm.eval(); pol.eval()
    D = load("test"); S = D["scenes"]; n_sc = min(len(S), 300)
    # ---- forward model 本身的準確度（每個推法）
    pv_all, lab_all, errA_all, errB_all = [], [], [], []
    t_world = []
    tabs = {}
    for i in range(n_sc):
        t = time.time(); tab = wm.outcome_table(S[i]); t_world.append(time.time() - t); tabs[i] = tab
        pv_all.append(tab[0]); lab_all.append(D["valid"][i])
        m = D["valid"][i]
        errA_all.append(adiff(tab[2][m], D["dirA"][i][m])); errB_all.append(adiff(tab[3][m], D["dirB"][i][m]))
    pv_all, lab_all = np.concatenate(pv_all), np.concatenate(lab_all)
    eA, eB = np.concatenate(errA_all), np.concatenate(errB_all)
    world_acc = dict(valid_auc=round(auc(pv_all, lab_all), 4), valid_rate=round(float(lab_all.mean()), 4),
                     dirA_err_median=round(float(np.median(eA)), 2), dirB_err_median=round(float(np.median(eB)), 2),
                     dirA_within15=round(float((eA <= 15).mean()), 3), dirB_within15=round(float((eB <= 15).mean()), 3))
    # ---- 查詢：每個場景 2 個「從可行推法來的目標」+ 2 個隨機目標
    Q = []
    for i in range(n_sc):
        vk = np.flatnonzero(D["valid"][i])
        for q in range(4):
            if q < 2 and len(vk):
                j = rng.choice(vk); thA = (D["dirA"][i][j] + rng.normal(0, 5)) % 360; thB = (D["dirB"][i][j] + rng.normal(0, 5)) % 360
            else:
                thA, thB = rng.uniform(0, 360, 2)
            Q.append((i, float(thA), float(thB)))
    rec = {m: dict(feas_score=[], succ=[], t=[]) for m in ("policy", "world", "hybrid")}
    truth = []
    for i, thA, thB in Q:
        V, Cu, dA, dB = D["valid"][i], D["cush"][i], D["dirA"][i], D["dirB"][i]
        ok = ok_set(V, dA, dB, thA, thB); truth.append(ok.any())
        t = time.time()
        with torch.no_grad():
            la, lf = pol(S[i:i + 1], np.array([thA]), np.array([thB]))
        p = torch.softmax(la[0], 0).numpy(); pf = float(torch.sigmoid(lf[0])); j1 = int(np.argmax(p))
        rec["policy"]["t"].append(time.time() - t); rec["policy"]["feas_score"].append(pf); rec["policy"]["succ"].append(bool(ok[j1]))
        t = time.time(); j, sc = world_plan(tabs[i], thA, thB)
        rec["world"]["t"].append(time.time() - t + float(np.mean(t_world))); rec["world"]["feas_score"].append(sc); rec["world"]["succ"].append(bool(ok[j]))
        top50 = np.argsort(-p)[:max(K_SWEEP)]
        v5, a5, b5 = sim_subset(S[i], top50)
        g5 = v5 & (adiff(a5, thA) <= TAU) & (adiff(b5, thB) <= TAU)
        for k in K_SWEEP:
            rec.setdefault(f"sweep{k}", []).append(bool(g5[:k].any()))
        t = time.time(); top = np.argsort(-p)[:K_HYB]
        v, a2, b2 = sim_subset(S[i], top)
        good = v & (adiff(a2, thA) <= TAU) & (adiff(b2, thB) <= TAU)
        rec["hybrid"]["t"].append(time.time() - t + rec["policy"]["t"][-1])
        rec["hybrid"]["feas_score"].append(float(good.any())); rec["hybrid"]["succ"].append(bool(good.any()))
    truth = np.array(truth)
    # search 的時間：完整模擬 3600 種推法
    t = time.time()
    for i in range(5):
        G.simulate_scene(S[i][0:2], S[i][2:4], S[i][4:6], float(S[i][6]))
    t_search = (time.time() - t) / 5
    summ = dict(n_scenes=n_sc, n_queries=len(Q), feasible_rate=round(float(truth.mean()), 3), world_model=world_acc,
                search=dict(success=1.0, feas_acc=1.0, sec=round(t_search, 3)))
    sweep = {k: round(float(np.array(rec.pop(f"sweep{k}"))[truth].mean()), 3) for k in K_SWEEP}
    summ["hybrid_k_sweep"] = sweep
    for m, r in rec.items():
        fs, sc = np.array(r["feas_score"]), np.array(r["succ"])
        summ[m] = dict(success=round(float(sc[truth].mean()), 3), feas_auc=round(auc(fs, truth), 3) if m != "hybrid" else None,
                       feas_acc=round(float(((fs > 0.5) == truth).mean()), 3), sec=round(float(np.mean(r["t"])), 4))
    # ---- 8 個真實場景
    summary = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
    plans = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
    real = []
    for name, p in plans.items():
        s = summary[f"{name}_arrowA_goal"]; up = lambda q: [q[0], G.H - q[1]]
        sv = np.array([*up(s["C"]), *up(s["A"]), *up(s["B"]), p["r_px"]], np.float32)
        V, Cu, dA, dB = G.simulate_scene(sv[0:2], sv[2:4], sv[4:6], float(sv[6]))
        thA, thB = p["goal_A"], p["goal_B"]; ok = ok_set(V, dA, dB, thA, thB)
        with torch.no_grad():
            la, lf = pol(sv[None], np.array([thA]), np.array([thB]))
        pr = torch.softmax(la[0], 0).numpy(); j1 = int(np.argmax(pr)); top = np.argsort(-pr)[:K_HYB]
        jw, sw = world_plan(wm.outcome_table(sv), thA, thB)
        real.append(dict(scene=name, plan07_both_ok=p["both_ok"], search_feasible=bool(ok.any()),
                         policy_feas_prob=round(float(torch.sigmoid(lf[0])), 3), policy_top1_ok=bool(ok[j1]),
                         policy_top1_push=[float(j1 // N_DIST), float(DISTS[j1 % N_DIST])],
                         hybrid_ok=bool(ok[top].any()), world_ok=bool(ok[jw]), world_score=round(sw, 3)))
        print(real[-1], flush=True)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(dict(summary=summ, real_scenes=real), open(os.path.join(HERE, "results", "eval.json"), "w"), indent=1)
    L = [f"測試：{n_sc} 個沒看過的隨機場景、{len(Q)} 個查詢（{summ['feasible_rate']*100:.0f}% 做得到）", "",
         "| 方法 | 成功率（做得到的查詢） | 可行判斷準確率 | 可行判斷 AUC | 每個查詢的時間 |", "|---|---|---|---|---|",
         f"| 窮舉搜尋（07） | 1.0（定義） | 1.0 | — | {summ['search']['sec']:.2f} s |"]
    names = {"policy": "inverse model top-1", "world": "forward model 上規劃", "hybrid": f"inverse model 前 {K_HYB} 個 + 模擬器驗證"}
    for m in ("policy", "world", "hybrid"):
        r = summ[m]; L.append(f"| {names[m]} | {r['success']} | {r['feas_acc']} | {r['feas_auc'] if r['feas_auc'] is not None else '—'} | {r['sec']*1000:.1f} ms |")
    L += ["", "混合方法：inverse model 前 k 個推法 + 模擬器驗證的成功率：" + "、".join(f"k={k}：{v}" for k, v in summ["hybrid_k_sweep"].items())]
    w = summ["world_model"]
    L += ["", f"forward model（每個推法）：可行與否 AUC {w['valid_auc']}；A、B 方向誤差中位數 {w['dirA_err_median']}°、{w['dirB_err_median']}°（15° 以內：{w['dirA_within15']}、{w['dirB_within15']}）",
          "", "| 真實場景 | 07 規劃可行 | 窮舉可行（同規則） | 網路判斷可行機率 | 網路 top-1 對 | 混合對 | forward model 規劃對 |", "|---|---|---|---|---|---|---|"]
    for r in real:
        L.append(f"| {r['scene']} | {int(r['plan07_both_ok'])} | {int(r['search_feasible'])} | {r['policy_feas_prob']} | {int(r['policy_top1_ok'])} | {int(r['hybrid_ok'])} | {int(r['world_ok'])} |")
    open(os.path.join(HERE, "results", "eval.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
