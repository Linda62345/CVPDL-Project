"""第二層：找出回合結束畫面裡「物體清單上沒有」的東西（原型）。

  python extras.py --memory objects.npz --memory_image orig.png --frame end.png --out extras.npz [--preview p.jpg]

做法（所有場景同一組設定）：
  1. 回合結束畫面同樣用 objects.py 的 SAM2 規則切出物體。
  2. 每個物體去記憶清單裡找配對：面積比在 1/AREA_RATIO～AREA_RATIO 之間、顏色直方圖相關係數 > HIST_MIN。
     物體可以移動，所以不看位置。
  3. 找不到配對的，而且所在位置在原圖裡也不是同一個東西（和原圖同位置的像素差 > PIX_DIFF）→ 清單外的東西。
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objects import sam2_masks, select  # noqa: E402

AREA_RATIO, HIST_MIN, PIX_DIFF = 2.5, 0.5, 18


def hist(img, m):
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    h = cv2.calcHist([hsv], [0, 1], m.astype(np.uint8), [18, 8], [0, 180, 0, 256])
    return cv2.normalize(h, h).flatten()


def find_extras(mem_img, mem_masks, img, masks):
    mh = [hist(mem_img, m) for m in mem_masks]
    ma = mem_masks.reshape(len(mem_masks), -1).sum(1)
    out = []
    for m in masks:
        a, h = m.sum(), hist(img, m)
        ok = [i for i in range(len(mem_masks)) if 1 / AREA_RATIO <= a / ma[i] <= AREA_RATIO]
        best = max((cv2.compareHist(h, mh[i], cv2.HISTCMP_CORREL) for i in ok), default=-1)
        same_place = np.abs(img[m].astype(np.int16) - mem_img[m].astype(np.int16)).mean() <= PIX_DIFF
        if best < HIST_MIN and not same_place:
            out.append(m)
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ("memory", "memory_image", "frame", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--preview")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    mem_img = cv2.cvtColor(cv2.imread(a.memory_image), cv2.COLOR_BGR2RGB)
    img = cv2.cvtColor(cv2.imread(a.frame), cv2.COLOR_BGR2RGB)
    mem = np.load(a.memory)["masks"]
    masks = [k["segmentation"] for k in select(sam2_masks(img, a.device), img.shape[:2])]
    ex = find_extras(mem_img, mem, img, masks)
    np.savez_compressed(a.out, masks=np.stack(ex) if ex else np.zeros((0,) + img.shape[:2], bool))
    if a.preview:
        p = img.copy()
        for m in ex:
            p[m] = (0.4 * p[m] + 0.6 * np.array([255, 0, 0])).astype(np.uint8)
            cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(p, cnts, -1, (255, 255, 0), 2)
        cv2.imwrite(a.preview, cv2.cvtColor(p, cv2.COLOR_RGB2BGR))
    print(f"[extras] {len(ex)} of {len(masks)} objects not in memory -> {a.out}")


if __name__ == "__main__":
    main()
