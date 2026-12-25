"""自動驗證：一支生成的影片有沒有照指令做（不用訓練、不用 GPU）。

  python verify.py --video v.mp4 --x 485 --y 375 --angle 180

在施力點周圍撒一圈追蹤點，用光流（Lucas-Kanade）一幀一幀追到最後：
  move     追蹤點的位移中位數（像素）
  cos      位移方向和指令方向的夾角餘弦（1 = 完全同向）
  persist  追到最後還在的點的比例（物體中途消失、變形，點會追丟）；追到畫面邊界才丟的算還在（滾出畫面）
  score    = persist × max(cos, 0) × min(move / MOVE_OK, 1)，0 到 1，越高越像「照指令執行」
"""
import argparse, math, os, sys
import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402

R = 14          # 追蹤點撒在施力點周圍這個半徑內
MOVE_OK = 60    # 位移到這個像素數就算「有動」
EDGE = 24       # 離畫面邊界這麼近才追丟的，算滾出畫面
FB = 2.0        # 前後向光流的容許誤差（像素）


def verify(frames, x, y, angle):
    g = [cv2.cvtColor(np.asarray(f), cv2.COLOR_RGB2GRAY) for f in frames]
    h, w = g[0].shape
    pts = np.array([[x + dx, y + dy] for dx in range(-R, R + 1, 4) for dy in range(-R, R + 1, 4) if dx * dx + dy * dy <= R * R], np.float32)
    p0 = pts.copy(); cur = pts.copy(); alive = np.ones(len(pts), bool); last = pts.copy()
    lk = dict(winSize=(21, 21), maxLevel=3)
    for a, b in zip(g[:-1], g[1:]):
        if not alive.any():
            break
        nxt, st, _ = cv2.calcOpticalFlowPyrLK(a, b, cur[:, None], None, **lk)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(b, a, nxt, None, **lk)
        ok = (st[:, 0] == 1) & (st2[:, 0] == 1) & (np.linalg.norm(back[:, 0] - cur, axis=1) < FB)
        nxt = nxt[:, 0]
        ok &= (nxt[:, 0] >= 0) & (nxt[:, 0] < w) & (nxt[:, 1] >= 0) & (nxt[:, 1] < h)
        alive &= ok
        cur = np.where(alive[:, None], nxt, cur); last = np.where(alive[:, None], nxt, last)
    edge = (last[:, 0] < EDGE) | (last[:, 0] > w - EDGE) | (last[:, 1] < EDGE) | (last[:, 1] > h - EDGE)
    persist = float((alive | edge).mean())
    d = np.median(last - p0, axis=0); move = float(np.linalg.norm(d))
    u = np.array([math.cos(math.radians(angle)), -math.sin(math.radians(angle))])   # 影像座標 y 往下
    cos = float(d @ u / move) if move > 1e-6 else 0.0
    return dict(move=move, cos=cos, persist=persist, score=persist * max(cos, 0) * min(move / MOVE_OK, 1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    for k in ("x", "y", "angle"):
        ap.add_argument("--" + k, type=float, required=True)
    a = ap.parse_args()
    print(verify(read_video(a.video)[0], a.x, a.y, a.angle))
