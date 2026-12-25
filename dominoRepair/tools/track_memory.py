"""第二層：把記憶裡的物體一路追蹤過所有回合（SAM2 影片傳播，CPU 也能跑）。

  python track_memory.py --objects objects.npz --videos turn1.mp4 turn2.mp4 ... --out tracks.npz [--step 4]

  1. 把各回合影片依序接起來，每 STEP 幀取一幀（每回合的最後一幀一定保留）。
  2. 只追「有動過」的物體：物體遮罩有 MOVED_FRAC 以上落在動過的區域
     （灰階模糊後和第 0 幀差 > MOVE_THR 的幀數 ≥ MOVE_FRAMES；比 memory.py 嚴，避免光影閃爍讓整個背景都要追）。
     沒動的物體留在原位，不用追。
  3. 輸出：masks (T,N,H,W)（packbits）、ids（追蹤的物體在清單裡的編號）、turn_end（每回合最後一幀在 T 裡的位置）。
"""
import argparse
import os
import shutil
import sys
import tempfile

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402
from track import SAM2_CFG, SAM2_CKPT  # noqa: E402

MOVED_FRAC = 0.3
MOVE_THR, MOVE_FRAMES = 25, 3   # 「動過」= 和第 0 幀的差 > MOVE_THR，且至少 MOVE_FRAMES 幀（光影閃一下不算）


def load_frames(videos, step):
    frames, turn_end = [], []
    for p in videos:
        v = [np.asarray(f) for f in read_video(p)[0]]
        idx = list(range(0, len(v), step))
        if idx[-1] != len(v) - 1:
            idx.append(len(v) - 1)
        frames += [v[i] for i in idx]
        turn_end.append(len(frames) - 1)
    return frames, turn_end


def propagate(frames, init_masks, device="cpu"):
    import torch
    from sam2.build_sam import build_sam2_video_predictor
    pred = build_sam2_video_predictor(SAM2_CFG, SAM2_CKPT, device=device)
    tmp = tempfile.mkdtemp(prefix="sam2_mem_")
    try:
        for i, f in enumerate(frames):
            cv2.imwrite(os.path.join(tmp, f"{i:05d}.jpg"), cv2.cvtColor(f, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        out = np.zeros((len(frames), len(init_masks)) + frames[0].shape[:2], bool)
        with torch.inference_mode():
            state = pred.init_state(video_path=tmp, offload_video_to_cpu=True, offload_state_to_cpu=True)
            for i, m in enumerate(init_masks):
                pred.add_new_mask(state, frame_idx=0, obj_id=i, mask=m)
            for fi, obj_ids, logits in pred.propagate_in_video(state):
                ms = (logits[:, 0] > 0).cpu().numpy()
                for j, oid in enumerate(obj_ids):
                    out[fi, oid] = ms[j]
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--objects", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", type=int, default=4)
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    import torch
    torch.set_num_threads(os.cpu_count())
    objs = np.load(a.objects)["masks"]
    frames, turn_end = load_frames(a.videos, a.step)
    g = np.stack([cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (5, 5), 0) for f in frames]).astype(np.int16)
    moved = (np.abs(g - g[0]) > MOVE_THR).sum(0) >= MOVE_FRAMES
    frac = (objs & moved).reshape(len(objs), -1).sum(1) / np.maximum(objs.reshape(len(objs), -1).sum(1), 1)
    ids = np.nonzero(frac >= MOVED_FRAC)[0]
    print(f"[track_memory] {len(frames)} frames, tracking {len(ids)} of {len(objs)} objects (moved)")
    masks = propagate(frames, objs[ids], a.device) if len(ids) else np.zeros((len(frames), 0) + frames[0].shape[:2], bool)
    np.savez_compressed(a.out, masks=np.packbits(masks, axis=-1), shape=np.array(masks.shape), ids=ids,
                        turn_end=np.array(turn_end), all_masks=objs)
    print(f"[track_memory] saved {a.out}")


if __name__ == "__main__":
    main()
