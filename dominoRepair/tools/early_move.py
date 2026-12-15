"""目標物有沒有「還沒被碰到就自己動」的自動判斷（不需 GPU）。

  python early_move.py video.mp4 [...]      檔名需含 tgt_coords_<x>_<y>（Goal Force 輸出的檔名格式）

做法：以目標座標為中心，比較每一幀和第 0 幀的差異。
  inner = 目標物中心的小框（±r）：開始變化 = 目標物動了
  ring  = 小框外面一圈（±r 到 ±R）：開始變化 = 有東西靠近（或目標物自己移出來）
ring 比 inner 早變化 → 先有東西靠近才動（正常）；inner 先變化或同時 → 疑似自己先動。
輸出每支影片：inner 起動幀、ring 起動幀、判斷。
"""
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402


def onset(curve, thr, run=3):
    """第一個連續 run 幀都超過門檻的幀；沒有就回 None。"""
    above = curve > thr
    for t in range(len(curve) - run + 1):
        if above[t:t + run].all():
            return t
    return None


def analyse(path, r=20, R=56, thr=12.0, gap=2):
    tx, ty = map(float, re.search(r"tgt_coords_([\d.]+)_([\d.]+)", path).groups())
    v = np.stack([np.asarray(f, np.float32) for f in read_video(path)[0]])
    H, W = v.shape[1:3]
    cx, cy = int(tx * W), int((1 - ty) * H)
    d = np.abs(v - v[0]).mean(-1)                                  # [T,H,W]
    box = lambda k: (slice(max(cy - k, 0), cy + k), slice(max(cx - k, 0), cx + k))
    inner = d[(slice(None),) + box(r)]
    outer = d[(slice(None),) + box(R)]
    inner_c = inner.mean((1, 2))
    ring_c = (outer.sum((1, 2)) - inner.sum((1, 2))) / (outer[0].size - inner[0].size)
    # ring 用「變化最大的 10% 像素」的平均，才抓得到剛進來的小東西
    ring_px = outer.copy()
    ring_px[(slice(None),) + tuple(slice(R - r, R + r) for _ in range(2))] = 0
    k = max(int(ring_px[0].size * 0.1), 1)
    ring_top = np.sort(ring_px.reshape(len(v), -1), 1)[:, -k:].mean(1)
    ti, tr = onset(inner_c, thr), onset(ring_top, thr * 2)
    if ti is None:
        verdict = "目標物沒動"
    elif tr is None or ti < tr + gap:
        verdict = "疑似自己先動"
    else:
        verdict = "被靠近後才動"
    return dict(inner_onset=ti, ring_onset=tr, verdict=verdict, inner=inner_c, ring=ring_top, ring_mean=ring_c)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        a = analyse(p)
        name = re.search(r"step-3000__(.+?)__", p)
        tag = re.search(r"(seed_\d+[^/]*)\.mp4", p).group(1)
        print(f"{(name.group(1) if name else os.path.basename(p)):18s} {tag:12s} inner {a['inner_onset']}  ring {a['ring_onset']}  → {a['verdict']}")
