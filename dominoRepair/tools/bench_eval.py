"""瑕疵基準評分：修復結果和真值（Goal Force 原版）比。

  python bench_eval.py --gt orig.mp4 --bench_dir <dir> --kind blur --video <要評的影片> [--fix_json x.json]
指標（只算失真開始之後的幀）：
  psnr_region   失真區域內的 PSNR（越高越接近真值）
  psnr_outside  失真區域外的 PSNR（修復不該動到其他地方；只受影片重新編碼影響）
  sharp_ratio   失真區域清晰度 / 真值（1 = 一樣清楚；生成式修復「合理但不同」時 PSNR 低，但這個不受影響）
  pips_ratio    失真區域偵測到的點數 / 真值
  recall/precision  偵測：被標出的骨牌 vs 真的加了失真的骨牌
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video, sharpness, detect_pips  # noqa: E402


def psnr(a, b, m):
    if m.sum() == 0:
        return float("nan")
    d = (a.astype(np.float32) - b.astype(np.float32))[m]
    mse = (d ** 2).mean()
    return float(10 * np.log10(255 ** 2 / max(mse, 1e-6)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--bench_dir", required=True)
    ap.add_argument("--kind", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--fix_json", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    gt, _ = read_video(args.gt)
    v, _ = read_video(args.video)
    info = json.load(open(os.path.join(args.bench_dir, f"{args.kind}_gt.json")))
    H, W = info["shape"]
    region = np.unpackbits(np.load(os.path.join(args.bench_dir, f"{args.kind}_gtregion.npy")))[:H * W].reshape(H, W).astype(bool)
    onset = min(d["onset"] for d in info["dominoes"])
    T = min(len(gt), len(v))
    pr = [psnr(gt[t], v[t], region) for t in range(onset, T)]
    po = [psnr(gt[t], v[t], ~region) for t in range(onset, T)]
    # 不要求逐像素一致的外觀指標（生成式修復可能「合理但不同」）：清晰度與點數，和真值比
    rm = region.astype(np.uint8)
    sh = [sharpness(v[t], rm) / max(1e-6, sharpness(gt[t], rm)) for t in range(onset, T)]
    pp = [len(detect_pips(v[t], region)) for t in range(onset, T)]
    pg = [len(detect_pips(gt[t], region)) for t in range(onset, T)]
    res = dict(kind=args.kind, video=os.path.basename(args.video), psnr_region=float(np.mean(pr)),
               psnr_region_last=pr[-1], psnr_outside=float(np.mean(po)),
               sharp_ratio=float(np.mean(sh)), pips_ratio=float(np.sum(pp) / max(1, np.sum(pg))))
    if args.fix_json:
        fl = {d["id"] for d in json.load(open(args.fix_json))["flagged"] if d["type"] == "post_rest"}
        true = {d["id"] for d in info["dominoes"]}
        res.update(recall=len(fl & true) / len(true), precision=len(fl & true) / max(1, len(fl)),
                   flagged=sorted(fl), true=sorted(true))
    s = json.dumps(res)
    print(s)
    if args.out:
        open(args.out, "w").write(s)


if __name__ == "__main__":
    main()
