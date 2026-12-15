"""
訓練 WorldModel 和 Policy（models.py），只用 CPU。
資料：data/shard_*.npz（gen_data.py），最後 10 個 shard（1000 個場景）留作測試，不參與訓練。
用法：goal-force/venv/bin/python twoGoal/experiments/10_learned_planner/train.py --model world|policy --steps 30000
輸出：ckpt/<model>.pt、logs/train_<model>.log
"""
import argparse, glob, os, sys, time
import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from models import WorldModel, Policy, good_set, DISTS, N_ANG, N_DIST  # noqa: E402

N_TEST_SHARDS = 10


def load(split):
    fs = sorted(glob.glob(os.path.join(HERE, "data", "shard_*.npz")))
    fs = fs[:-N_TEST_SHARDS] if split == "train" else fs[-N_TEST_SHARDS:]
    d = [np.load(f) for f in fs]
    cat = lambda k: np.concatenate([x[k] for x in d])
    return dict(scenes=cat("scenes"), valid=cat("valid"), cush=cat("cush"), dirA=cat("dirA").astype(np.float32), dirB=cat("dirB").astype(np.float32))


def push_of(j):
    return (j // N_DIST).astype(float), DISTS[j % N_DIST]


def batch_world(D, rng, n):
    S = D["scenes"]; V = D["valid"]
    has = np.where(V.any(1))[0]
    i = np.concatenate([rng.choice(has, n // 2), rng.integers(0, len(S), n - n // 2)])
    j = np.empty(n, int)
    for k in range(n // 2):
        j[k] = rng.choice(np.flatnonzero(V[i[k]]))
    j[n // 2:] = rng.integers(0, N_ANG * N_DIST, n - n // 2)
    a, d = push_of(j)
    v = V[i, j]; c = np.clip(D["cush"][i, j], 0, 2); dA = D["dirA"][i, j]; dB = D["dirB"][i, j]
    return S[i], a, d, v, c, dA, dB


def unit(deg):
    r = np.radians(deg); return torch.tensor(np.stack([np.cos(r), np.sin(r)], 1), dtype=torch.float32)


def batch_policy(D, rng, n, p_from_valid=0.7, noise=5.0):
    S = D["scenes"]; V = D["valid"]
    i = rng.integers(0, len(S), n)
    thA = rng.uniform(0, 360, n); thB = rng.uniform(0, 360, n)
    G = np.zeros((n, N_ANG * N_DIST), bool)
    for k in range(n):
        vk = np.flatnonzero(V[i[k]])
        if len(vk) and rng.random() < p_from_valid:
            j = rng.choice(vk)
            thA[k] = (D["dirA"][i[k], j] + rng.normal(0, noise)) % 360; thB[k] = (D["dirB"][i[k], j] + rng.normal(0, noise)) % 360
        G[k] = good_set(V[i[k]], D["cush"][i[k]], D["dirA"][i[k]], D["dirB"][i[k]], thA[k], thB[k])
    return S[i], thA, thB, G


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--bs", type=int, default=0); ap.add_argument("--threads", type=int, default=10); ap.add_argument("--lr", type=float, default=1e-3)
    a = ap.parse_args(); torch.set_num_threads(a.threads); torch.manual_seed(0); rng = np.random.default_rng(0)
    D = load("train"); print("train scenes", len(D["scenes"]), "valid rate", D["valid"].mean(), flush=True)
    net = WorldModel() if a.model == "world" else Policy()
    bs = a.bs or (1024 if a.model == "world" else 256)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.lr, total_steps=a.steps, pct_start=0.05)
    os.makedirs(os.path.join(HERE, "ckpt"), exist_ok=True); t0 = time.time(); run = []
    for step in range(1, a.steps + 1):
        if a.model == "world":
            S, ang, dist, v, c, dA, dB = batch_world(D, rng, bs)
            lv, lc, pA, pB = net(S, ang, dist)
            vt = torch.tensor(v, dtype=torch.float32); m = vt > 0
            loss = F.binary_cross_entropy_with_logits(lv, vt)
            if m.any():
                loss = loss + F.cross_entropy(lc[m], torch.tensor(c)[m].long()) \
                    + (1 - (pA[m] * unit(dA)[m]).sum(1)).mean() * 5 + (1 - (pB[m] * unit(dB)[m]).sum(1)).mean() * 5
        else:
            S, thA, thB, G = batch_policy(D, rng, bs)
            la, lf = net(S, thA, thB)
            feas = torch.tensor(G.any(1), dtype=torch.float32); Gt = torch.tensor(G)
            loss = F.binary_cross_entropy_with_logits(lf, feas)
            if feas.any():
                lp = torch.log_softmax(la, 1)
                inset = torch.logsumexp(lp.masked_fill(~Gt, -1e9), 1)       # log P(推法落在好推法集合裡)
                loss = loss - inset[feas > 0].mean()
        opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); sched.step()
        run.append(loss.item())
        if step % 500 == 0:
            print(f"step {step} loss {np.mean(run):.4f} ({time.time() - t0:.0f}s)", flush=True); run = []
        if step % 5000 == 0 or step == a.steps:
            torch.save(net.state_dict(), os.path.join(HERE, "ckpt", f"{a.model}.pt"))


if __name__ == "__main__":
    main()
