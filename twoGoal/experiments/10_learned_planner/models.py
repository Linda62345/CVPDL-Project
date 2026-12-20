"""
兩個學習式模型（只用 CPU 訓練，PyTorch 已在 goal-force 的 venv 裡）：

1. WorldModel（forward model，取代模擬器）
   輸入：場景（C、A、B、半徑）+ 一個推法（方向、距離）
   輸出：valid 的 logit（母球先撞 A、A 比 B 先、B 在影片內被撞、碰邊 ≤ 2）、碰邊次數（0/1/2）、A 和 B 的方向（cos, sin）
   推法方向用「相對於 C→A 方向的角度」的 Fourier 特徵（撞不撞得到 A 主要看這個角度），再加上絕對角度（碰邊和方向有關）。
   規劃：把 3600 種推法一次丟進模型，選「預測可行而且方向最接近目標」的推法（類似 MPC 的 shooting）。

2. Policy（inverse model，攤銷式規劃器）
   輸入：場景 + 兩個目標方向
   輸出：3600 種推法的機率分布（可以有多個峰：同一組目標常常有好幾種推法）+ 做得到的機率
   訓練目標：模擬器窮舉找到的「好推法集合」G；loss = −log(落在 G 裡的機率總和)，不用硬選一個答案。
"""
import math
import numpy as np
import torch
import torch.nn as nn

W, H = 832.0, 480.0
N_ANG, N_DIST = 360, 10
SF = 18  # scene_feats 的維度
DISTS = np.round(np.geomspace(80, 1500, 10), 1)


def scene_feats(S):
    """S: (B, 7) = Cx, Cy, Ax, Ay, Bx, By, r（像素，y 向上）→ (B, SF)"""
    S = torch.as_tensor(S, dtype=torch.float32)
    C, A, B, r = S[:, 0:2], S[:, 2:4], S[:, 4:6], S[:, 6:7]
    sc = torch.tensor([W, H])
    def rel(p, q):
        d = q - p; n = d.norm(dim=1, keepdim=True)
        return torch.cat([d / n.clamp(min=1e-6), n / W], 1)
    return torch.cat([C / sc, A / sc, B / sc, r / W, rel(C, A), rel(C, B), rel(A, B), (A - C).norm(dim=1, keepdim=True) / r / 20,
                      (B - A).norm(dim=1, keepdim=True) / r / 20], 1)


def goal_feats(thA, thB):
    a, b = torch.deg2rad(torch.as_tensor(thA, dtype=torch.float32)), torch.deg2rad(torch.as_tensor(thB, dtype=torch.float32))
    return torch.stack([a.cos(), a.sin(), b.cos(), b.sin()], 1)


def mlp(i, h, o, n=4):
    layers, d = [], i
    for _ in range(n):
        layers += [nn.Linear(d, h), nn.LayerNorm(h), nn.SiLU()]; d = h
    return nn.Sequential(*layers, nn.Linear(d, o))


class WorldModel(nn.Module):
    K_REL, K_ABS = 48, 4

    def __init__(self, h=512):
        super().__init__()
        self.net = mlp(SF + 2 * self.K_REL + 2 * self.K_ABS + 1, h, 1 + 3 + 4, n=5)

    def push_feats(self, S, ang_deg, dist):
        S = torch.as_tensor(S, dtype=torch.float32)
        ca = torch.atan2(S[:, 3] - S[:, 1], S[:, 2] - S[:, 0])
        a = torch.deg2rad(torch.as_tensor(ang_deg, dtype=torch.float32))
        k1 = torch.arange(1, self.K_REL + 1, dtype=torch.float32); k2 = torch.arange(1, self.K_ABS + 1, dtype=torch.float32)
        phi = (a - ca)[:, None] * k1; ab = a[:, None] * k2
        ld = torch.log(torch.as_tensor(dist, dtype=torch.float32) / 300.0)[:, None]
        return torch.cat([phi.cos(), phi.sin(), ab.cos(), ab.sin(), ld], 1)

    def forward(self, S, ang_deg, dist):
        x = torch.cat([scene_feats(S), self.push_feats(S, ang_deg, dist)], 1)
        o = self.net(x)
        dA = o[:, 4:6] / o[:, 4:6].norm(dim=1, keepdim=True).clamp(min=1e-6)
        dB = o[:, 6:8] / o[:, 6:8].norm(dim=1, keepdim=True).clamp(min=1e-6)
        return o[:, 0], o[:, 1:4], dA, dB

    @torch.no_grad()
    def outcome_table(self, s):
        """一個場景的 3600 種推法 → p_valid, cush 機率, dirA, dirB（度）"""
        a, d = np.meshgrid(np.arange(N_ANG, dtype=float), DISTS, indexing="ij")
        S = np.repeat(np.asarray(s, np.float32)[None], N_ANG * N_DIST, 0)
        lv, lc, dA, dB = self(S, a.ravel(), d.ravel())
        deg = lambda u: (torch.rad2deg(torch.atan2(u[:, 1], u[:, 0])) % 360).numpy()
        return torch.sigmoid(lv).numpy(), torch.softmax(lc, 1).numpy(), deg(dA), deg(dB)


class Policy(nn.Module):
    def __init__(self, h=1024):
        super().__init__()
        self.body = mlp(SF + 4, h, h, n=4)
        self.act = nn.Linear(h, N_ANG * N_DIST)
        self.feas = nn.Linear(h, 1)

    def forward(self, S, thA, thB):
        z = self.body(torch.cat([scene_feats(S), goal_feats(thA, thB)], 1))
        return self.act(z), self.feas(z)[:, 0]


def adiff(a, b):
    return np.abs((np.asarray(a) - np.asarray(b) + 180) % 360 - 180)


def good_set(valid, cush, dA, dB, thA, thB, tau=15.0):
    """和 07 規劃器同一套規則：A、B 都在 tau 內；有不碰邊的就只要不碰邊的，否則 1 次，再否則 2 次。"""
    ok = valid & (adiff(dA, thA) <= tau) & (adiff(dB, thB) <= tau)
    for c in (0, 1, 2):
        g = ok & (cush == c)
        if g.any():
            return g
    return ok
