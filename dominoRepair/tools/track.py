"""SAM2 追蹤每一張骨牌。

1. 第 0 幀：SAM2 自動遮罩 → 只保留和米白色區域重疊、大小像一張骨牌的遮罩 → 去重
   （或從 --init 讀既有的 frame-0 遮罩，讓修復前後的影片用同一組骨牌 ID）。
2. SAM2 video predictor 把每張骨牌傳播到所有幀。
3. 輸出 <out>.npz：masks (T, N, H, W) bool（packbits 壓縮）、init_masks (N, H, W)。

用法：
  python track.py --video x.mp4 --out x_tracks.npz [--init other_tracks.npz]
"""
import argparse
import os
import shutil
import sys
import tempfile

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GF, read_video, cream_mask, table_roi, save_tracks, load_tracks  # noqa: E402,F401

SAM2_DIR = os.path.join(GF, "models", "sam2")
SAM2_CKPT = os.path.join(SAM2_DIR, "sam2.1_hiera_large.pt")
SAM2_CFG = "configs/sam2.1/sam2.1_hiera_l.yaml"


def discover_dominoes(frame, device, min_area=60, max_area=5000):
    """第 0 幀找出每張骨牌的遮罩。"""
    import torch
    from sam2.build_sam import build_sam2
    from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator

    model = build_sam2(SAM2_CFG, SAM2_CKPT, device=device)
    gen = SAM2AutomaticMaskGenerator(
        model, points_per_side=64, points_per_batch=128, pred_iou_thresh=0.7,
        stability_score_thresh=0.85, crop_n_layers=1, min_mask_region_area=30)
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
        anns = gen.generate(frame)
    del model, gen
    torch.cuda.empty_cache()

    cream = cream_mask(frame, table_roi(frame.shape)) > 0
    cream = cv2.dilate(cream.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    cands = []
    for a in anns:
        m = a["segmentation"]
        area = int(m.sum())
        if area < min_area or area > max_area:
            continue
        ys, xs = np.nonzero(m)
        h, w = np.ptp(ys) + 1, np.ptp(xs) + 1
        ov = (m & cream).sum() / area
        # 大部分是米白色；或是「直立的長條」且部分米白（近處骨牌正面在陰影裡，顏色偏暗）
        if not (ov >= 0.6 or (ov >= 0.25 and h >= 1.5 * w)):
            continue
        if h < 8:                                     # 桌邊的小雜點
            continue
        if xs.min() <= 2 or ys.min() <= 2 or xs.max() >= m.shape[1] - 3 or ys.max() >= m.shape[0] - 3:
            continue                                  # 碰到畫面邊緣（桌邊、桌布）
        if area < 0.45 * h * w:                       # 太不規則（例如一串骨牌的外框）
            continue
        rect = area / max(1.0, float(np.prod(cv2.minAreaRect(np.stack([xs, ys], 1).astype(np.float32))[1])))
        cands.append((area, m, h / w >= 1.6 and rect >= 0.75))

    # 去重（兩階段）：
    #   1) 由大到小，先收「完整直立骨牌」形狀的遮罩（SAM 常把骨牌從中線切成兩半，先收整張）
    #   2) 再由小到大補其他候選；和已保留的遮罩重疊 > 30% 就丟掉（整群的大遮罩自然被排除）
    kept = []

    def free(m, area):
        return all((m & k).sum() <= 0.3 * min(area, k.sum()) for k in kept)

    for area, m, upright in sorted(cands, key=lambda t: -t[0]):
        if upright and free(m, area):
            kept.append(m)
    for area, m, upright in sorted(cands, key=lambda t: t[0]):
        if not upright and free(m, area):
            kept.append(m)
    print(f"[track] SAM2 found {len(anns)} masks, kept {len(kept)} domino candidates", flush=True)
    return np.stack(kept) if kept else np.zeros((0,) + frame.shape[:2], bool)


def propagate(frames, init_masks, device):
    import torch
    from sam2.build_sam import build_sam2_video_predictor

    pred = build_sam2_video_predictor(SAM2_CFG, SAM2_CKPT, device=device)
    tmp = tempfile.mkdtemp(prefix="sam2_frames_")
    try:
        for i, f in enumerate(frames):
            cv2.imwrite(os.path.join(tmp, f"{i:05d}.jpg"), cv2.cvtColor(f, cv2.COLOR_RGB2BGR),
                        [cv2.IMWRITE_JPEG_QUALITY, 95])
        T, N = len(frames), len(init_masks)
        H, W = frames[0].shape[:2]
        out = np.zeros((T, N, H, W), bool)
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
            state = pred.init_state(video_path=tmp, offload_video_to_cpu=True, offload_state_to_cpu=True)
            for i, m in enumerate(init_masks):
                if m.sum() < 5:      # 空遮罩（已消失的骨牌）就不追，該 ID 保持全 0
                    continue
                pred.add_new_mask(state, frame_idx=0, obj_id=i, mask=m)
            for fi, obj_ids, logits in pred.propagate_in_video(state):
                ms = (logits[:, 0] > 0).cpu().numpy()
                for j, oid in enumerate(obj_ids):
                    out[fi, oid] = ms[j]
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        del pred
        torch.cuda.empty_cache()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--init", default=None, help="沿用另一份 tracks 的第 0 幀遮罩（同一場景、同一組 ID）")
    ap.add_argument("--init_last", default=None,
                    help="用另一份 tracks 的最後一幀遮罩當起點（兩回合：第二回合接著第一回合的骨牌 ID）")
    args = ap.parse_args()
    device = "cuda"
    frames, _ = read_video(args.video)
    if args.init_last:
        prev, prev_init = load_tracks(args.init_last)
        init_masks = prev[-1]
        # 第一回合消失的骨牌（終幀遮罩太小）用它最後一個夠大的遮罩
        for i in range(init_masks.shape[0]):
            if init_masks[i].sum() < 0.2 * max(1, prev_init[i].sum()):
                for t in range(prev.shape[0] - 1, -1, -1):
                    if prev[t, i].sum() >= 0.2 * prev_init[i].sum():
                        init_masks[i] = prev[t, i]
                        break
    elif args.init:
        _, init_masks = load_tracks(args.init)
    else:
        init_masks = discover_dominoes(frames[0], device)
    masks = propagate(frames, init_masks, device)
    save_tracks(args.out, masks, init_masks)
    print(f"[track] saved {args.out}: T={masks.shape[0]} N={masks.shape[1]}")


if __name__ == "__main__":
    main()
