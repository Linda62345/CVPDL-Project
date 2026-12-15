"""第三層（原型）：已知物體有沒有「變成別的東西」——用 DINOv2 語意特徵比對原圖和每回合結束時的同一個物體。

  python deform.py --tracks tracks.npz --memory_image orig.png --videos turn1.mp4 ... --out_dir dir [--step 4]

對每個被追蹤的物體：
  原圖裡的樣子（第 0 幀遮罩）vs 每回合最後一幀的樣子（追蹤遮罩），各自裁成正方形、遮罩外填灰，
  DINOv2-small 取 CLS 特徵，算 cosine 相似度。相似度低 → 外觀在語意上變了（例：兵變成另一種棋子）。
  移動、旋轉、倒下、光影變化應該仍然相似（DINOv2 對這些相對不敏感）——這是要驗證的假設。
輸出：<out_dir>/deform.json（每個物體每回合的相似度）、deform.jpg（相似度最低的幾個物體的對照）。
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402
from extras_track import load_tracks  # noqa: E402
from track_memory import load_frames  # noqa: E402

MODEL = "facebook/dinov2-small"
PAD, SIZE, MIN_PIX = 0.15, 224, 150
REST_IOU = 0.7
MODE = os.environ.get("DEFORM_MODE", "patch")   # 裁切外擴比例、輸入大小、遮罩太小（被擋住／出畫面）就不比


def crop(img, m):
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    s = int(max(y1 - y0, x1 - x0) * (1 + 2 * PAD)) + 1
    cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
    out = np.full((s, s, 3), 128, np.uint8)
    H, W = m.shape
    sy0, sx0 = cy - s // 2, cx - s // 2
    a0, b0 = max(sy0, 0), max(sx0, 0)
    a1, b1 = min(sy0 + s, H), min(sx0 + s, W)
    sub = np.where(m[a0:a1, b0:b1, None], img[a0:a1, b0:b1], 128)
    out[a0 - sy0:a1 - sy0, b0 - sx0:b1 - sx0] = sub
    return cv2.resize(out, (SIZE, SIZE), interpolation=cv2.INTER_AREA)


class Feat:
    def __init__(self, device="cpu"):
        from transformers import AutoModel
        self.m = AutoModel.from_pretrained(MODEL, token=False).to(device).eval()
        self.dev = device
        self.mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
        self.std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)

    @torch.no_grad()
    def __call__(self, crops):
        x = torch.from_numpy(np.stack(crops)).permute(0, 3, 1, 2).float() / 255
        x = ((x - self.mean) / self.std).to(self.dev)
        h = torch.nn.functional.normalize(self.m(pixel_values=x).last_hidden_state, dim=-1)
        return h[:, 0].cpu().numpy(), h[:, 1:].cpu().numpy()   # CLS、patch（16×16）


def patch_score(p0, m0, p1, m1):
    """目前物體每個 patch 在原本物體裡找最像的 patch，取平均：部分被擋、轉了方向都還能配對，變成別的東西才會低。"""
    a, b = p1[m1], p0[m0]
    if len(a) == 0 or len(b) == 0:
        return None
    return float((a @ b.T).max(1).mean())


def patch_mask(c):
    g = (np.abs(c.astype(np.int16) - 128).sum(-1) > 6).astype(np.float32)
    return cv2.resize(g, (16, 16), interpolation=cv2.INTER_AREA).flatten() > 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--memory_image", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out_dir", required=True)
    ap.add_argument("--step", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    masks, ids, turn_end = load_tracks(a.tracks)
    frames, _ = load_frames(a.videos, a.step)
    mem = cv2.cvtColor(cv2.imread(a.memory_image), cv2.COLOR_BGR2RGB)
    F = Feat()
    res, pairs, rest = {}, [], []
    for j, oid in enumerate(ids):
        m0 = masks[0, j]
        if m0.sum() < MIN_PIX:
            continue
        c0 = crop(mem, m0)
        cs, ks = [], []
        for k, t in enumerate(turn_end):
            mt = masks[t, j]
            if mt.sum() < MIN_PIX:
                continue
            cs.append(crop(frames[t], mt)); ks.append(k + 1)
        if not cs:
            continue
        f, p = F([c0] + cs)
        pm = [patch_mask(c) for c in [c0] + cs]
        if MODE == "cls":
            sims = (f[1:] @ f[0]).tolist()
        else:
            sims = [patch_score(p[0], pm[0], p[i], pm[i]) for i in range(1, len(pm))]
            ks = [k for k, s in zip(ks, sims) if s is not None]; cs = [c for c, s in zip(cs, sims) if s is not None]
            sims = [s for s in sims if s is not None]
        res[int(oid)] = {f"turn{k}": round(s, 3) for k, s in zip(ks, sims)}
        for k, s, c in zip(ks, sims, cs):
            pairs.append((s, int(oid), k, c0, c))
        # 「靜止中的物體不該變」：上一回合結束 → 這一回合結束，位置幾乎沒變（IoU > REST_IOU）的物體，用同一個遮罩比外觀
        prev = [(0, mem)] + [(t, frames[t]) for t in turn_end]
        for k in range(1, len(prev)):
            ta, ia = prev[k - 1]; tb, ib = prev[k]
            ma, mb = masks[ta, j], masks[tb, j]
            if ma.sum() < MIN_PIX or mb.sum() < MIN_PIX or (ma & mb).sum() / (ma | mb).sum() < REST_IOU:
                continue
            u = ma | mb
            others = np.delete(masks[[ta, tb]], j, axis=1).any(axis=(0, 1))   # 被其他追蹤物體蓋住的部分不算（棋子滑過棋盤格）
            u = u & ~cv2.dilate(others.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
            if u.sum() < MIN_PIX:
                continue
            ca, cb = crop(ia, u), crop(ib, u)
            _, pa = F([ca])
            _, pb = F([cb])
            sc = patch_score(pa[0], patch_mask(ca), pb[0], patch_mask(cb))
            if sc is not None:
                rest.append((sc, int(oid), k, ca, cb))
    json.dump(res, open(os.path.join(a.out_dir, "deform.json"), "w"), indent=1)
    rest.sort(key=lambda p: p[0])
    for s_, oid, k, *_ in rest[:6]:
        print(f"[deform-rest] object {oid} turn {k} (did not move): similarity {s_:.3f}")
    rows = []
    for s_, oid, k, ca, cb in rest[:8]:
        r = np.hstack([cv2.resize(ca, (128, 128)), cv2.resize(cb, (128, 128))]).copy()
        cv2.putText(r, f"#{oid} t{k} {s_:.2f}", (3, 14), 0, 0.45, (255, 255, 0), 1)
        rows.append(r)
    if rows:
        cv2.imwrite(os.path.join(a.out_dir, "deform_rest.jpg"), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))
    pairs.sort(key=lambda p: p[0])
    rows = []
    for s, oid, k, c0, c in pairs[:8]:
        r = np.hstack([cv2.resize(c0, (128, 128)), cv2.resize(c, (128, 128))]).copy()
        cv2.putText(r, f"#{oid} t{k} {s:.2f}", (3, 14), 0, 0.45, (255, 255, 0), 1)
        rows.append(r)
    if rows:
        cv2.imwrite(os.path.join(a.out_dir, "deform.jpg"), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))
    for s, oid, k, *_ in pairs[:8]:
        print(f"[deform] object {oid} turn {k}: similarity {s:.3f}")
    print(f"[deform] {len(res)} objects compared -> {a.out_dir}")


if __name__ == "__main__":
    main()
