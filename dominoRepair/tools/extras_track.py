"""第二層：用追蹤結果找出每回合結束時「清單外」的東西（取代 extras.py 的單張比對）。

  python extras_track.py --tracks tracks.npz --memory_image orig.png --videos turn1.mp4 ... --out_dir dir

每回合最後一幀：
  1. 用 objects.py 同一套規則切出畫面上的物體（候選）。
  2. 候選有 COVER 以上被「追蹤到的記憶物體」蓋住 → 是原本的物體（就算移動、倒下、半出畫面）。
  3. 否則若和原圖同位置的像素差 ≤ PIX_DIFF → 沒動的背景或沒動的物體。
  4. 都不是 → 清單外的東西。
輸出：<out_dir>/turn<k>_extras.npz、turn<k>_extras.jpg，並印出每回合的數量。
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402
from objects import sam2_masks, select  # noqa: E402

COVER, PIX_DIFF, NCC_SAME = 0.5, 18, 0.6
HIST_MIN, AREA_RANGE = 0.5, (0.4, 2.5)   # 已知物體「外觀大幅改變」：色彩直方圖相關 < HIST_MIN 或面積比超出範圍
SHADOW_DARK, SHADOW_TOUCH = 0.7, 24   # 影子：平均亮度 < 周圍的 SHADOW_DARK 倍，且離已知物體 ≤ SHADOW_TOUCH 像素（和 SHADOW_PAD 一致）
CHANGE_THR, MIN_CHANGE, SHADOW_PAD = 30, 0.0005, 24   # 第二種候選：和原圖差很多、又不是追蹤物體的區域（抓 SAM 不會切的影子、斑點）


def load_tracks(path):
    z = np.load(path)
    T, N, H, W = z["shape"]
    return np.unpackbits(z["masks"], axis=-1)[..., :W].astype(bool).reshape(T, N, H, W), z["ids"], z["turn_end"]


def change_candidates(img, mem_img, known):
    """和原圖差很多、又不在任何追蹤物體（現在或原本的位置）裡的連通區域。"""
    g = lambda x: cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY), (5, 5), 0).astype(np.int16)
    ch = ((np.abs(g(img) - g(mem_img)) > CHANGE_THR) & ~known).astype(np.uint8)
    ch = cv2.morphologyEx(ch, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(ch)
    return [lab == i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= MIN_CHANGE * ch.size]


def same_as_memory(m, img, mem_img):
    """這塊和原圖同位置是不是同一個東西：像素差小，或紋理相關性高（容許整體偏色／變亮變暗）。"""
    if np.abs(img[m].astype(np.int16) - mem_img[m].astype(np.int16)).mean() <= PIX_DIFF:
        return True
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    a = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY).astype(np.float32)
    b = cv2.cvtColor(mem_img[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY).astype(np.float32)
    w = cv2.dilate(m[y0:y1, x0:x1].astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    a, b = a[w] - a[w].mean(), b[w] - b[w].mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return den > 0 and (a * b).sum() / den >= NCC_SAME


def hist(img, m):
    h = cv2.calcHist([cv2.cvtColor(img, cv2.COLOR_RGB2HSV)], [0, 1], m.astype(np.uint8), [18, 8], [0, 180, 0, 256])
    return cv2.normalize(h, h).flatten()


def changed_objects(tracked, tracked0, img, mem_img, H, W):
    """追蹤到、但外觀和記憶差很多的物體（追蹤跟錯、或物體走樣）。只看完整在畫面內的物體。"""
    out = []
    for m0, mt in zip(tracked0, tracked):
        if mt.sum() < 50 or m0.sum() < 50:
            continue
        ys, xs = np.nonzero(mt)
        if ys.min() <= 2 or xs.min() <= 2 or ys.max() >= H - 3 or xs.max() >= W - 3:
            r = mt.sum() / m0.sum()               # 碰到畫面邊緣：面積本來就會變，只看顏色
            bad = cv2.compareHist(hist(img, mt), hist(mem_img, m0), cv2.HISTCMP_CORREL) < HIST_MIN
        else:
            r = mt.sum() / m0.sum()
            bad = (not AREA_RANGE[0] <= r <= AREA_RANGE[1]) or \
                cv2.compareHist(hist(img, mt), hist(mem_img, m0), cv2.HISTCMP_CORREL) < HIST_MIN
        if bad:
            out.append(mt)
    return out


def is_attached_shadow(m, img, tracked_any):
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    ring = (cv2.dilate(m.astype(np.uint8), np.ones((21, 21), np.uint8)) > 0) & ~m & ~tracked_any
    if ring.sum() < 20 or g[m].mean() >= SHADOW_DARK * np.median(g[ring]):
        return False
    near = cv2.dilate(tracked_any.astype(np.uint8), np.ones((2 * SHADOW_TOUCH + 1,) * 2, np.uint8)) > 0
    return bool((m & near).any())


def classify(cands, tracked, img, mem_img, tracked0=None):
    known = tracked.any(0) if len(tracked) else np.zeros(img.shape[:2], bool)
    known = cv2.dilate(known.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    # 物體移走後露出來的地方：每個追蹤物體「原本在、現在不在」的部分（沒真的移動的物體不會留下這種區域）
    revealed = np.zeros(img.shape[:2], bool)
    if tracked0 is not None:
        for m0, mt in zip(tracked0, tracked):
            revealed |= m0 & ~(cv2.dilate(mt.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
    known0 = known | (cv2.dilate(revealed.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
    # 影子、接觸邊緣跟著物體走：第二種候選只看離所有追蹤物體 SHADOW_PAD 像素以外的地方
    pad = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * SHADOW_PAD + 1, 2 * SHADOW_PAD + 1))
    cands = list(cands) + change_candidates(img, mem_img, cv2.dilate(known0.astype(np.uint8), pad) > 0)
    out = []
    for m in cands:
        if (m & known).sum() / m.sum() >= COVER:
            continue
        if any((m & e).sum() > 0.5 * min(m.sum(), e.sum()) for e in out):   # 兩種候選重疊，只留一個
            continue
        if (m & known0).sum() / m.sum() >= COVER:      # 物體移走後露出來的背景
            continue
        if same_as_memory(m, img, mem_img):
            continue
        if len(tracked) and is_attached_shadow(m, img, tracked.any(0)):
            continue
        out.append(m)
    return out


def preview(img, masks, tracked, path, changed=()):
    p = img.copy()
    for m in changed:                                    # 洋紅：外觀大幅改變的已知物體
        p[m] = (0.5 * p[m] + 0.5 * np.array([255, 0, 255])).astype(np.uint8)
    for m in tracked:
        cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(p, cnts, -1, (0, 220, 255), 1)
    for m in masks:
        p[m] = (0.4 * p[m] + 0.6 * np.array([255, 0, 0])).astype(np.uint8)
        cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(p, cnts, -1, (255, 255, 0), 2)
    cv2.imwrite(path, cv2.cvtColor(p, cv2.COLOR_RGB2BGR))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--memory_image", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    mem_img = cv2.cvtColor(cv2.imread(a.memory_image), cv2.COLOR_BGR2RGB)
    masks, ids, turn_end = load_tracks(a.tracks)
    for k, (p, te) in enumerate(zip(a.videos, turn_end)):
        img = np.asarray(read_video(p)[0][-1])
        cands = [c["segmentation"] for c in select(sam2_masks(img, a.device), img.shape[:2])]
        ex = classify(cands, masks[te], img, mem_img, masks[0])
        ch = changed_objects(masks[te], masks[0], img, mem_img, *img.shape[:2])
        z = lambda L: np.stack(L) if L else np.zeros((0,) + img.shape[:2], bool)
        np.savez_compressed(os.path.join(a.out_dir, f"turn{k + 1}_extras.npz"), masks=z(ex), changed=z(ch))
        preview(img, ex, masks[te], os.path.join(a.out_dir, f"turn{k + 1}_extras.jpg"))   # 「外觀改變」不採用，不畫
        print(f"[extras_track] turn {k + 1}: {len(ex)} not in memory, {len(ch)} known objects changed a lot "
              f"({len(cands)} candidates, {masks.shape[1]} tracked)")


if __name__ == "__main__":
    main()
