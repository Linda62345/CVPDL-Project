"""
「規劃模型 ≠ 驗收模型」（research_plan_v4 第 3 步）：
用簡易 2D 模擬器（billiards2d）規劃出的推法，放到 pooltool（真實撞球物理：滑動→滾動摩擦、旋轉、桌邊）重新模擬，
看兩個目標還剩多少成功。v3 的「共同規劃 100%」是建構保證（規劃和驗收用同一個模擬器），這裡才是真正的檢驗。

- 場景：out/results.json 的 15 組配對 × 2 個 B 版本 × 3 種規劃器（first / seq / joint）。
- 桌子：2.24 × 1.12 m、沒有袋口（和 billiards2d 一樣），中心擊球（沒有加塞、沒有跳球）。
- 速度換算：pooltool 的球桿速度 V0 → 母球初速 ≈ 1.538 × V0（實測），所以 V0 = v / 1.538。
- 成功：A、B 第一次被撞後的移動方向，和目標相差都在 15° 內；A 必須先被母球撞到。
另外做 robust_joint：對 joint 的推法加雜訊（方向 ±0.5° 高斯、速度 ±5%）各 10 次，算 pooltool 下的成功率。
用法（要用 pooltool 的 venv）：.venv-pooltool/bin/python twoGoal/experiments/04_planner_sim/verify_pooltool.py
"""
import json, os
import numpy as np
import pooltool as pt

HERE = os.path.dirname(os.path.abspath(__file__))
TAU = 15.0
RATIO = 1.538
TABLE = pt.Table.from_table_specs(pt.objects.BilliardTableSpecs(l=1.12, w=2.24))


def adiff(a, b):
    return abs((a - b + 180) % 360 - 180)


def shoot(pos, angle, speed):
    ids = ["cue", "A", "B"]
    balls = {k: pt.Ball.create(k, xy=tuple(p)) for k, p in zip(ids, pos)}
    s = pt.System(table=TABLE, balls=balls, cue=pt.Cue(cue_ball_id="cue"))
    s.cue.set_state(V0=speed / RATIO, phi=float(angle) % 360, theta=0, a=0, b=0)
    pt.simulate(s, inplace=True)
    first = {}          # 每顆球第一次被別的球撞：(撞它的球, 撞完的移動方向, 時間)
    for e in s.events:
        if e.event_type.name.lower() != "ball_ball":
            continue
        i, j = e.ids
        for me, other in ((i, j), (j, i)):
            if me not in first:
                ag = next(a for a in e.agents if a.id == me)
                v = ag.final.state.rvw[1]
                first[me] = (other, float(np.degrees(np.arctan2(v[1], v[0])) % 360), e.time)
    return first


def judge(first, thA, thB):
    if "A" not in first or first["A"][0] != "cue":
        return False, 180.0, 180.0
    eA = adiff(first["A"][1], thA)
    eB = adiff(first["B"][1], thB) if "B" in first and first["B"][2] >= first["A"][2] else 180.0
    return (eA <= TAU and eB <= TAU), eA, eB


def main():
    d = json.load(open(os.path.join(HERE, "out", "results.json")))
    rng = np.random.default_rng(0)
    out = []
    for r in d["rows"]:
        pr = d["pairs"][r["pair"]]
        thA, thB = pr["thA"], pr["thB"][r["version"]]
        ok, eA, eB = judge(shoot(pr["pos"], r["angle"], r["speed"]), thA, thB)
        row = dict(pair=r["pair"], version=r["version"], planner=r["planner"], angle=r["angle"], speed=r["speed"],
                   success_2d=r["success"], success_pooltool=bool(ok), errA_pt=round(eA, 1), errB_pt=round(eB, 1))
        if r["planner"] == "joint":
            hits = 0
            for _ in range(10):
                o, _, _ = judge(shoot(pr["pos"], r["angle"] + rng.normal(0, 0.5), r["speed"] * rng.uniform(0.95, 1.05)), thA, thB)
                hits += o
            row["noisy_success_pooltool"] = hits / 10
        out.append(row)
        print(row, flush=True)
    summ = {}
    for pl in ("first", "seq", "joint"):
        rs = [x for x in out if x["planner"] == pl]
        pairs_ok_2d = sum(all(x["success_2d"] for x in rs if x["pair"] == p) for p in set(x["pair"] for x in rs))
        pairs_ok_pt = sum(all(x["success_pooltool"] for x in rs if x["pair"] == p) for p in set(x["pair"] for x in rs))
        summ[pl] = dict(n=len(rs), success_2d=sum(x["success_2d"] for x in rs), success_pooltool=sum(x["success_pooltool"] for x in rs),
                        pair_success_2d=pairs_ok_2d, pair_success_pooltool=pairs_ok_pt, n_pairs=len(set(x["pair"] for x in rs)))
        if pl == "joint":
            summ[pl]["noisy_success_pooltool_mean"] = round(float(np.mean([x["noisy_success_pooltool"] for x in rs])), 3)
    json.dump(dict(rows=out, summary=summ), open(os.path.join(HERE, "out", "verify_pooltool.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
