"""
直接用 pooltool 當 world model 規劃（research_plan_v4 第 3 步）。
和 verify_pooltool.py 同一批合成配對（out/results.json 的 15 組 × 2 個 B 版本），候選和 planner.py 一樣：
方向 0.5° 一格 × 速度 {0.8, 1.2, 1.6, 2.0, 2.5} m/s = 3600 個，全部在 pooltool 裡模擬。
- first：只看 A 的誤差；joint：max-min 餘裕，再取方向 ±1° 鄰居的最小值（穩健性）。
- 驗收：同一個推法加雜訊（方向 ±0.5° 高斯、速度 ±5%）各 10 次，在 pooltool 裡算成功率。
  （規劃和驗收都用 pooltool，所以「沒雜訊的成功」仍是建構保證；重點看雜訊下的成功率，和 2D 規劃 → pooltool 驗收比較。）
用法：.venv-pooltool/bin/python twoGoal/experiments/04_planner_sim/planner_pooltool.py
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verify_pooltool import shoot, judge, adiff, TAU  # noqa: E402

ANGS = np.arange(0, 360, 0.5)
SPEEDS = np.array([0.8, 1.2, 1.6, 2.0, 2.5])
NB = 2


def evaluate(pos, thA, thB):
    eA = np.full((len(ANGS), len(SPEEDS)), 180.0); eB = eA.copy(); ok = np.zeros_like(eA, bool)
    for i, a in enumerate(ANGS):
        for j, s in enumerate(SPEEDS):
            o, ea, eb = judge(shoot(pos, a, s), thA, thB)
            eA[i, j], eB[i, j], ok[i, j] = ea, eb, o
    return eA, eB, ok


def main():
    d = json.load(open(os.path.join(HERE, "out", "results.json")))
    rng = np.random.default_rng(0)
    rows = []
    cache = os.path.join(HERE, "out", "pooltool_grid_cache.npz")
    grids = dict(np.load(cache)) if os.path.exists(cache) else {}
    for pi, pr in enumerate(d["pairs"]):
        for v in (0, 1):
            thA, thB = pr["thA"], pr["thB"][v]
            key = f"p{pi}v{v}"
            t0 = time.time()
            if key + "_eA" in grids:
                eA, eB, ok = grids[key + "_eA"], grids[key + "_eB"], grids[key + "_ok"]
            else:
                eA, eB, ok = evaluate(pr["pos"], thA, thB)
                grids.update({key + "_eA": eA, key + "_eB": eB, key + "_ok": ok})
                np.savez_compressed(cache, **grids)
            n_ok = int(ok.sum())
            # first：A 誤差最小
            i1 = np.unravel_index(int(np.argmin(eA)), eA.shape)
            # joint：穩健 max-min 餘裕
            margin = np.where(eA < 180, np.minimum(TAU - eA, TAU - eB), -999.0)
            robust = margin.copy()
            for k in range(1, NB + 1):
                robust = np.minimum(robust, np.minimum(np.roll(margin, k, 0), np.roll(margin, -k, 0)))
            i2 = np.unravel_index(int(np.argmax(robust)), robust.shape)
            if robust[i2] < 0:                  # 沒有穩健解 → 用單點最好的（和 2D 的 planner.py 一樣）
                i2 = np.unravel_index(int(np.argmax(margin)), margin.shape)
            for name, (ia, isp) in (("first_pt", i1), ("joint_pt", i2)):
                a, s = float(ANGS[ia]), float(SPEEDS[isp])
                hits = sum(judge(shoot(pr["pos"], a + rng.normal(0, 0.5), s * rng.uniform(0.95, 1.05)), thA, thB)[0] for _ in range(10))
                rows.append(dict(pair=pi, version=v, planner=name, angle=a, speed=s, success=bool(ok[ia, isp]),
                                 errA=round(float(eA[ia, isp]), 1), errB=round(float(eB[ia, isp]), 1),
                                 robust=round(float(robust[ia, isp]), 1), noisy_success=hits / 10, n_feasible=n_ok))
            print(key, f"feasible={n_ok}", rows[-2]["success"], rows[-1]["success"], rows[-1]["noisy_success"], f"{time.time() - t0:.0f}s", flush=True)
    summ = {}
    for pl in ("first_pt", "joint_pt"):
        rs = [r for r in rows if r["planner"] == pl]
        pairs = sorted(set(r["pair"] for r in rs))
        summ[pl] = dict(success=sum(r["success"] for r in rs), n=len(rs),
                        pair_success=sum(all(r["success"] for r in rs if r["pair"] == p) for p in pairs), n_pairs=len(pairs),
                        noisy_success_mean=round(float(np.mean([r["noisy_success"] for r in rs])), 3))
    summ["feasible_cases"] = sum(1 for r in rows if r["planner"] == "joint_pt" and r["n_feasible"] > 0)
    json.dump(dict(rows=rows, summary=summ), open(os.path.join(HERE, "out", "planner_pooltool.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
