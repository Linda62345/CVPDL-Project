"""
學習式規劃器的訓練資料（research_plan_v5 延伸：learned world model + amortized planner）。
用 04 的 2D 模擬器（物理和 07 規劃器 v2 相同：影片尺度減速度 50.8 px/s²、畫面邊框當桌邊、影片 5.4 秒）
在隨機場景上模擬所有推法，存下每個推法的結果。

場景：832×480 的畫面，球半徑 14–48 px（我們 8 張照片的範圍），母球 C、A、B 隨機擺放、互不重疊。
推法：方向 0–359°（每 1°）× 推的距離 10 種（80–1500 px，等比）= 3600 種。
每個推法的結果：
  valid  = 母球先撞 A、A 比 B 先被撞、B 在影片內被撞、B 被撞之前碰邊 ≤ 2 次（同 07 允許碰邊的規則）
  cush   = B 被撞之前的碰邊次數；dirA、dirB = A、B 第一次被撞的方向（度，0° = 右、90° = 上）
座標：像素、y 向上（和 07 的 CSV、方向定義相同）。
輸出：data/shard_<k>.npz（scenes: (S, 7) = Cx, Cy, Ax, Ay, Bx, By, r；valid/cush/dirA/dirB: (S, 3600)）
用法：goal-force/venv/bin/python twoGoal/experiments/10_learned_planner/gen_data.py --scenes 6000 --workers 12
"""
import argparse, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "04_planner_sim"))
from billiards2d import Sim, ang, R  # noqa: E402

W, H = 832, 480
DECEL = 50.77            # px/s²（06 校準）
VIDEO_SEC = 81 / 15
ANGS = np.arange(360.0)
DISTS = np.round(np.geomspace(80, 1500, 10), 1)
MAX_CUSH = 2


def push_grid():
    a, d = np.meshgrid(ANGS, DISTS, indexing="ij")
    return a.ravel(), d.ravel()


def simulate_scene(C, A, B, r):
    """C、A、B：像素、y 向上。回傳 valid, cush, dirA, dirB（各 3600）。"""
    sim = Sim(table=(W, H), r=r, decel=DECEL, t_max=VIDEO_SEC + 0.5)
    a, d = push_grid()
    res = sim.run(np.array([C, A, B], float), 0, a, np.sqrt(2 * DECEL * d))
    jmin = 0.05 * r / R
    JA, JB = res["first_J"][:, 1], res["first_J"][:, 2]
    hitA = np.linalg.norm(JA, axis=-1) >= jmin; hitB = np.linalg.norm(JB, axis=-1) >= jmin
    tA, tB = res["first_t"][:, 1], res["first_t"][:, 2]
    cush = res["first_cush"][:, 2]
    valid = (res["first_by"][:, 1] == 0) & hitA & hitB & (tA <= tB) & (tB <= VIDEO_SEC) & (cush <= MAX_CUSH)
    dirA = np.where(hitA, ang(JA[:, 0], JA[:, 1]), np.nan); dirB = np.where(hitB, ang(JB[:, 0], JB[:, 1]), np.nan)
    return valid, np.clip(cush, 0, 9), dirA, dirB


def random_scene(rng):
    r = rng.uniform(14, 48)
    while True:
        P = np.stack([rng.uniform(r * 1.5, W - r * 1.5, 3), rng.uniform(r * 1.5, H - r * 1.5, 3)], 1)
        dm = min(np.linalg.norm(P[i] - P[j]) for i in range(3) for j in range(i + 1, 3))
        if dm >= 2.5 * r:
            return P, r


def work(args):
    k, n, seed, out = args
    path = os.path.join(out, f"shard_{k:03d}.npz")
    if os.path.exists(path):
        return k
    rng = np.random.default_rng(seed)
    S = np.zeros((n, 7), np.float32); V = np.zeros((n, 3600), bool); Cu = np.zeros((n, 3600), np.int8)
    DA = np.zeros((n, 3600), np.float16); DB = np.zeros((n, 3600), np.float16)
    for i in range(n):
        P, r = random_scene(rng)
        v, c, da, db = simulate_scene(P[0], P[1], P[2], r)
        S[i] = [*P.ravel(), r]; V[i] = v; Cu[i] = c; DA[i] = np.nan_to_num(da, nan=-1); DB[i] = np.nan_to_num(db, nan=-1)
    np.savez_compressed(path + ".tmp.npz", scenes=S, valid=V, cush=Cu, dirA=DA, dirB=DB)
    os.replace(path + ".tmp.npz", path)
    return k


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--scenes", type=int, default=6000); ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--per_shard", type=int, default=100); ap.add_argument("--out", default=os.path.join(HERE, "data"))
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    jobs = [(k, a.per_shard, 1000 + k, a.out) for k in range(a.scenes // a.per_shard)]
    t0 = time.time()
    with Pool(a.workers) as pool:
        for i, k in enumerate(pool.imap_unordered(work, jobs)):
            print(f"[{time.time() - t0:7.0f}s] shard {k} done ({i + 1}/{len(jobs)})", flush=True)


if __name__ == "__main__":
    main()
