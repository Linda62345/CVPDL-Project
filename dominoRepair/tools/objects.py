"""第二層的物體清單：從使用者給的原圖自動切出每個物體（SAM2 自動遮罩 + 固定的過濾規則，所有場景同一組設定）。

  python objects.py --image orig.png --out objects.npz [--preview preview.jpg] [--device cpu]

規則（不針對任何場景）：
  1. 面積在畫面的 MIN_AREA～MAX_AREA 之間（太小是雜點，太大是背景／桌面）。
  2. 由大到小處理；和已保留的遮罩 IoU > DUP_IOU 視為重複，丟掉。
  3. 大部分（> PART_FRAC）落在已保留遮罩裡的，視為物體的一部分（花紋、反光），丟掉。
輸出：masks (N,H,W) bool、areas、boxes (x0,y0,x1,y1)、scores。
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from track import SAM2_CFG, SAM2_CKPT  # noqa: E402

MIN_AREA, MAX_AREA = 0.0008, 0.12
DUP_IOU, PART_FRAC = 0.7, 0.8


def sam2_masks(img, device):
    import torch
    from sam2.build_sam import build_sam2
    from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator
    model = build_sam2(SAM2_CFG, SAM2_CKPT, device=device)
    gen = SAM2AutomaticMaskGenerator(model, points_per_side=32, points_per_batch=64, pred_iou_thresh=0.8,
                                     stability_score_thresh=0.9, min_mask_region_area=50)
    with torch.inference_mode():
        return gen.generate(img)


def select(anns, hw):
    n = hw[0] * hw[1]
    anns = [a for a in anns if MIN_AREA * n <= a["area"] <= MAX_AREA * n]
    anns.sort(key=lambda a: -a["area"])
    kept = []
    for a in anns:
        m = a["segmentation"]
        ok = True
        for k in kept:
            inter = np.logical_and(m, k["segmentation"]).sum()
            if inter / np.logical_or(m, k["segmentation"]).sum() > DUP_IOU or inter / m.sum() > PART_FRAC:
                ok = False
                break
        if ok:
            kept.append(a)
    return kept


def preview(img, masks, path):
    out = img.copy()
    rng = np.random.default_rng(0)
    for i, m in enumerate(masks):
        c = rng.integers(60, 255, 3)
        out[m] = (0.45 * out[m] + 0.55 * c).astype(np.uint8)
        cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(out, cnts, -1, (255, 255, 255), 1)
        ys, xs = np.nonzero(m)
        cv2.putText(out, str(i), (int(xs.mean()) - 6, int(ys.mean()) + 5), 0, 0.5, (0, 0, 0), 3)
        cv2.putText(out, str(i), (int(xs.mean()) - 6, int(ys.mean()) + 5), 0, 0.5, (255, 255, 255), 1)
    cv2.imwrite(path, cv2.cvtColor(out, cv2.COLOR_RGB2BGR))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    img = cv2.cvtColor(cv2.imread(a.image), cv2.COLOR_BGR2RGB)
    kept = select(sam2_masks(img, a.device), img.shape[:2])
    masks = np.stack([k["segmentation"] for k in kept]) if kept else np.zeros((0,) + img.shape[:2], bool)
    boxes = np.array([[k["bbox"][0], k["bbox"][1], k["bbox"][0] + k["bbox"][2], k["bbox"][1] + k["bbox"][3]] for k in kept])
    np.savez_compressed(a.out, masks=masks, areas=masks.reshape(len(masks), -1).sum(1), boxes=boxes,
                        scores=np.array([k["predicted_iou"] for k in kept]))
    if a.preview:
        preview(img, masks, a.preview)
    print(f"[objects] {len(kept)} objects -> {a.out}")


if __name__ == "__main__":
    main()
