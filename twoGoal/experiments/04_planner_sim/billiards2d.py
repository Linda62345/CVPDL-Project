"""
輕量 2D 撞球動態模型（v0）：一次模擬很多個候選推法（向量化），輸出軌跡、碰撞事件、衝量、停點。

物理（俯視、桌面座標、公尺）
- 等質量、等半徑的圓盤；球對球是完全彈性碰撞（恢復係數 e_ball），沒有旋轉、沒有跳球。
- 桌面阻力：速度大小每秒減少 decel（等減速，滾動近似）。
- 顆星：矩形邊界反射，法向速度乘上 e_cushion。v0 沒有袋口。
- 時間步進 dt（預設 2 ms），所有候選同時算；最大速度 4 m/s 時每步移動 8 mm < 半徑，不會穿透。
可校準參數：decel、e_ball、e_cushion（之後用實拍影片 + SAM2 追蹤來擬合）。

衝量：球 i 在一次碰撞收到的衝量 J = m * Δv_i（m=1），方向就是它被推的方向。
只用 numpy，不需要額外安裝套件。
"""
import numpy as np

TABLE = (2.24, 1.12)      # 8 呎桌的球檯內框（公尺）
R = 0.028575              # 球半徑（公尺）


class Sim:
    def __init__(self, table=TABLE, r=R, decel=0.15, e_ball=0.95, e_cushion=0.8, dt=0.002, t_max=8.0):
        self.W, self.H = table
        self.r, self.decel, self.eb, self.ec, self.dt, self.t_max = r, decel, e_ball, e_cushion, dt, t_max

    def run(self, pos0, cue, angles_deg, speeds, record_traj=False, traj_every=10):
        """
        pos0: (n_balls, 2) 起始位置；cue: 母球的 index。
        angles_deg, speeds: 長度 N 的陣列，每一組是一個候選推法（母球初速方向和大小）。
        回傳 dict：
          first_J   (N, n, 2)  每顆球第一次被撞時收到的衝量（沒被撞 = 0）
          first_by  (N, n)     第一次是被哪顆球撞的（-1 = 沒被撞）
          first_t   (N, n)     第一次被撞的時間
          n_hits    (N, n)     被撞的次數
          first_cush(N, n)     該球第一次被撞時，所有球加起來已經碰過顆星的次數（v1 新增）
          n_cush    (N, n)     每顆球碰顆星的總次數（v1 新增）
          order     list[N] of list[(t, i, j)]  依時間排序的球對球碰撞事件
          final     (N, n, 2)  停點
          traj      (T, N, n, 2) 軌跡（record_traj=True 時）
        """
        pos0 = np.asarray(pos0, float); n = len(pos0); N = len(angles_deg)
        p = np.repeat(pos0[None], N, 0)                       # (N, n, 2)
        v = np.zeros_like(p)
        a = np.radians(np.asarray(angles_deg, float))
        v[:, cue, 0] = np.asarray(speeds) * np.cos(a)
        v[:, cue, 1] = np.asarray(speeds) * np.sin(a)
        first_J = np.zeros((N, n, 2)); first_by = -np.ones((N, n), int); first_t = np.full((N, n), np.inf)
        n_hits = np.zeros((N, n), int); events = [[] for _ in range(N)]
        n_cush = np.zeros((N, n), int); first_cush = -np.ones((N, n), int)
        traj = [p.copy()] if record_traj else None
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        lo, hi = np.array([self.r, self.r]), np.array([self.W - self.r, self.H - self.r])
        steps = int(self.t_max / self.dt)
        for k in range(steps):
            t = (k + 1) * self.dt
            # --- 移動 + 等減速
            sp = np.linalg.norm(v, axis=-1, keepdims=True)
            moving = sp[..., 0] > 1e-6
            if not moving.any():
                break
            p += v * self.dt
            new_sp = np.maximum(sp - self.decel * self.dt, 0)
            v *= np.where(sp > 0, new_sp / np.maximum(sp, 1e-12), 0)
            # --- 顆星
            for ax in (0, 1):
                hit_lo = (p[..., ax] < lo[ax]) & (v[..., ax] < 0)
                hit_hi = (p[..., ax] > hi[ax]) & (v[..., ax] > 0)
                hit = hit_lo | hit_hi
                n_cush += hit
                v[..., ax] = np.where(hit, -self.ec * v[..., ax], v[..., ax])
                p[..., ax] = np.clip(p[..., ax], lo[ax], hi[ax])
            # --- 球對球
            for i, j in pairs:
                d = p[:, j] - p[:, i]
                dist = np.linalg.norm(d, axis=-1)
                nrm = d / np.maximum(dist, 1e-12)[:, None]
                vrel = np.sum((v[:, i] - v[:, j]) * nrm, -1)     # i 往 j 靠近的速度
                col = (dist < 2 * self.r) & (vrel > 0)
                if not col.any():
                    continue
                Jm = (1 + self.eb) / 2 * vrel                        # 等質量：衝量大小
                Jv = Jm[:, None] * nrm * col[:, None]
                v[:, i] -= Jv; v[:, j] += Jv
                # 把重疊推開，避免下一步又判定碰撞
                ov = np.where(col, 2 * self.r - dist, 0)[:, None] * nrm / 2
                p[:, i] -= ov; p[:, j] += ov
                for b, other, J in ((j, i, Jv), (i, j, -Jv)):
                    newly = col & (first_by[:, b] < 0)
                    first_J[newly, b] = J[newly]; first_by[newly, b] = other; first_t[newly, b] = t
                    first_cush[newly, b] = n_cush[newly].sum(-1)
                    n_hits[col, b] += 1
                for idx in np.nonzero(col)[0]:
                    events[idx].append((round(t, 3), i, j))
            if record_traj and k % traj_every == 0:
                traj.append(p.copy())
        out = dict(first_J=first_J, first_by=first_by, first_t=first_t, n_hits=n_hits, order=events, final=p.copy(),
                   first_cush=first_cush, n_cush=n_cush)
        if record_traj:
            traj.append(p.copy()); out["traj"] = np.stack(traj)
        return out


def ang(vx, vy):
    return np.degrees(np.arctan2(vy, vx)) % 360


def adiff(a, b):
    return np.abs((np.asarray(a) - np.asarray(b) + 180) % 360 - 180)
