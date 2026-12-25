"""依 Goal Force 的輸入 CSV 自動產生「把目標物在前段時間鎖成起始圖」需要的兩個檔案（不看生成結果、不用人設定）。

  python lock_target.py --csv scene.csv --out out_dir [--radius 48] [--frames 12] [--until 0]

輸出 out_dir/<scene>_static.mp4（起始圖重複 81 幀，給 --repaint_video）和 out_dir/<scene>_lock.npy（給 --repaint_mask）。
遮罩 [21, 60, 104]：1 = 模型自由生成；目標座標周圍 radius 像素、前 frames 幀 = 0（鎖成起始圖）。
--until S（0–1）：不整段鎖死，只在噪聲等級高於 S 的去噪步驟鎖住，之後放開（遮罩值設成 S）。
"""
import argparse
import csv
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_video  # noqa: E402
from regen import HL, TL, WL, lat_t  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--radius", type=int, default=48)
    ap.add_argument("--frames", type=int, default=12)
    ap.add_argument("--until", type=float, default=0.0)
    a = ap.parse_args()
    r = next(csv.DictReader(open(a.csv, encoding="utf-8")))
    W, H = int(float(r["width"])), int(float(r["height"]))
    x, y = float(r["target_coordx"]), H - float(r["target_coordy"])   # CSV 的 y 從下面算
    img = Image.open(os.path.join(os.path.dirname(a.csv), "images", r["image"])).convert("RGB").resize((W, H))
    name = os.path.splitext(os.path.basename(a.csv))[0]
    os.makedirs(a.out, exist_ok=True)
    write_video(os.path.join(a.out, name + "_static.mp4"), [np.asarray(img)] * 81, 16, quality=10)
    m = np.ones((TL, HL, WL), np.float32)
    x0, x1 = max(0, int((x - a.radius) // 8)), min(WL, int(-(-(x + a.radius) // 8)))
    y0, y1 = max(0, int((y - a.radius) // 8)), min(HL, int(-(-(y + a.radius) // 8)))
    m[:lat_t(a.frames) + 1, y0:y1, x0:x1] = a.until
    np.save(os.path.join(a.out, name + "_lock.npy"), m)
    print(f"[lock] {name}: target pixel ({x:.0f}, {y:.0f}), box x {x0 * 8}-{x1 * 8} y {y0 * 8}-{y1 * 8}, "
          f"latent frames 0-{lat_t(a.frames)} (pixel frames 0-{4 * lat_t(a.frames)}), value {a.until}")


if __name__ == "__main__":
    main()
