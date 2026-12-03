"""人工檢查用的對照影片與關鍵幀圖（只用現有實驗輸出，不需 GPU）。

  python make_review.py [out_dir]      預設 dominoRepair/review/

每組對照輸出三個檔：
  <name>_grid.mp4    各方法並排、放慢（8 fps），紅框 = 該方法修改的區域
  <name>_zoom.mp4    同上，但只放大修改區域（差異都在這裡）
  <name>_frames.jpg  每個方法 × 5 個時間點（放大區域）
"""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TOPIC, read_video, write_video  # noqa: E402

EXP = os.path.join(TOPIC, "experiments")
SLOW_FPS = 8


def label(img, text, sub=None):
    bar = np.zeros((30, img.shape[1], 3), np.uint8)
    cv2.putText(bar, text, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    if sub:
        (tw, _), _ = cv2.getTextSize(sub, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.putText(bar, sub, (img.shape[1] - tw - 8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1, cv2.LINE_AA)
    return np.vstack([bar, img])


def outline(img, mask, color=(255, 40, 40)):
    if mask is None or not mask.any():
        return img
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = img.copy()
    cv2.drawContours(out, cs, -1, color, 1, cv2.LINE_AA)
    return out


def load_masks(path, n):
    if not path or not os.path.exists(path):
        return [None] * n
    fr, _ = read_video(path)
    ms = [f.mean(-1) > 127 for f in fr]
    return (ms + [ms[-1]] * n)[:n]


def grid(panels, cols):
    h, w = panels[0].shape[:2]
    rows = []
    for r in range(0, len(panels), cols):
        row = panels[r:r + cols]
        row += [np.zeros((h, w, 3), np.uint8)] * (cols - len(row))
        rows.append(np.hstack(row))
    return np.vstack(rows)


def even(img):
    h, w = img.shape[:2]
    return img[:h - h % 2, :w - w % 2]


def bbox(masks_list, shape, pad=30, min_size=(200, 120)):
    acc = np.zeros(shape, bool)
    for ms in masks_list:
        for m in ms:
            if m is not None:
                acc |= m
    if not acc.any():
        return None
    ys, xs = np.nonzero(acc)
    H, W = shape
    x0, x1, y0, y1 = xs.min() - pad, xs.max() + pad, ys.min() - pad, ys.max() + pad
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = max(x1 - x0, min_size[0]), max(y1 - y0, min_size[1])
    x0, x1 = int(max(0, cx - w / 2)), int(min(W, cx + w / 2))
    y0, y1 = int(max(0, cy - h / 2)), int(min(H, cy + h / 2))
    return x0, y0, x1, y1


def crop(img, box, target_w):
    x0, y0, x1, y1 = box
    c = img[y0:y1, x0:x1]
    s = target_w / c.shape[1]
    return cv2.resize(c, (target_w, int(round(c.shape[0] * s))), interpolation=cv2.INTER_CUBIC)


def compare(name, items, out_dir, cols=4, key_from=None, mask_for_all=None, title=None):
    """items: list of (label, video_path, mask_video_path or None)。"""
    items = [it for it in items if os.path.exists(it[1])]
    if len(items) < 2:
        print(f"[review] skip {name}: only {len(items)} videos")
        return
    vids = [read_video(p)[0] for _, p, _ in items]
    T = min(len(v) for v in vids)
    masks = [load_masks(mp, T) for _, _, mp in items]
    if mask_for_all is not None:            # 原版／真值也畫出修復區域，方便對照
        shared = load_masks(mask_for_all, T)
        masks = [m if any(x is not None for x in m) else shared for m in masks]
    H, W = vids[0][0].shape[:2]
    box = bbox(masks, (H, W))
    names = [n for n, _, _ in items]
    sw = 416
    full, zoom = [], []
    for t in range(T):
        full.append(even(grid([label(cv2.resize(outline(v[t], m[t]), (sw, int(H * sw / W))), n, f"t={t}")
                               for v, m, n in zip(vids, masks, names)], cols)))
        if box is not None:
            zoom.append(even(grid([label(crop(outline(v[t], m[t]), box, 480), n, f"t={t}")
                                   for v, m, n in zip(vids, masks, names)], cols)))
    write_video(os.path.join(out_dir, f"{name}_grid.mp4"), full, SLOW_FPS)
    if zoom:
        write_video(os.path.join(out_dir, f"{name}_zoom.mp4"), zoom, SLOW_FPS)
    first = key_from if key_from is not None else \
        next((t for t in range(T) if any(m[t] is not None and m[t].any() for m in masks)), 0)
    idx = np.unique(np.linspace(max(0, first - 3), T - 1, 5).astype(int))
    rows = []
    for v, m, n in zip(vids, masks, names):
        cells = []
        for k, t in enumerate(idx):
            f = outline(v[t], m[t])
            c = crop(f, box, 340) if box is not None else cv2.resize(f, (340, int(H * 340 / W)))
            cells.append(label(c, n if k == 0 else "", f"t={t}"))
        rows.append(np.hstack(cells))
    img = np.vstack(rows)
    if title:
        img = label(img, title)
    cv2.imwrite(os.path.join(out_dir, f"{name}_frames.jpg"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"[review] {name}: {len(items)} videos, {T} frames, box {box}")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(TOPIC, "review")
    os.makedirs(out, exist_ok=True)
    off = os.path.join(EXP, "01_official_repair")
    v2 = os.path.join(EXP, "05_fix_v2")
    bench = os.path.join(EXP, "04_degrade_bench", "domino_push")
    t2 = os.path.join(EXP, "02_two_turn")
    p = os.path.join

    # 1. 有真值的基準：真值 / 失真 / 各修復方法
    for k in ["blur", "melt", "vanish", "smear"]:
        compare(f"bench_{k}", [
            ("ground truth (Goal Force)", p(off, "domino_push", "orig.mp4"), None),
            (f"degraded: {k}", p(bench, f"{k}.mp4"), None),
            ("v2 anchor (ours)", p(bench, f"{k}__anchor.mp4"), p(bench, f"{k}__anchor_mask.mp4")),
            ("VACE + ref (old fixed_ref)", p(bench, f"{k}__vace_ref.mp4"), p(bench, f"{k}__vace_ref_mask.mp4")),
            ("VACE inpaint", p(bench, f"{k}__vace_inpaint.mp4"), p(bench, f"{k}__vace_inpaint_mask.mp4")),
        ], out, cols=3, mask_for_all=p(bench, f"{k}__anchor_mask.mp4"))

    # 2. 官方影片：原版 / v2 / 舊方法
    for s in ["domino_push", "ball_push"]:
        compare(f"topic1_{s}", [
            ("orig (Goal Force)", p(off, s, "orig.mp4"), None),
            ("v2 ours: detect+transplant+VACE", p(v2, s, "v2_transplant_vace.mp4"), p(v2, s, "v2_transplant_vace_mask.mp4")),
            ("v2 ablation: transplant only", p(v2, s, "v2_transplant.mp4"), p(v2, s, "v2_transplant_mask.mp4")),
            ("v2 ablation: VACE + ref", p(v2, s, "v2_fixed_ref.mp4"), p(v2, s, "v2_fixed_ref_mask.mp4")),
            ("old v1 pose_hint", p(off, s, "pose_hint.mp4"), p(off, s, "pose_hint_mask.mp4")),
            ("old v1 paste_vace", p(off, s, "paste_vace.mp4"), p(off, s, "paste_vace_mask.mp4")),
        ], out, cols=3, mask_for_all=p(v2, s, "v2_transplant_vace_mask.mp4") if s == "domino_push" else p(off, s, "pose_hint_mask.mp4"))

    # 3. 子題 2
    compare("topic2", [
        ("M1 last frame", p(t2, "M1.mp4"), None),
        ("M1 + v2 fix (A static)", p(t2, "M1_fix.mp4"), p(t2, "M1_fix_mask.mp4")),
        ("M4 = M1 + lock", p(t2, "M1_lock.mp4"), None),
        ("M3 (old pose_hint repair)", p(t2, "M3.mp4"), None),
        ("M3v2 (v2 repair, new run)", p(t2, "M3v2.mp4"), None),
        ("M3v2 + lock", p(t2, "M3v2_lock.mp4"), None),
    ], out, cols=3, key_from=0)
    for key, t1 in [("M1", p(off, "domino_push", "orig.mp4")), ("M3v2", p(v2, "domino_push", "v2_transplant_vace.mp4"))]:
        p2 = p(t2, f"{key}.mp4")
        if not (os.path.exists(t1) and os.path.exists(p2)):
            continue
        a, b = read_video(t1)[0], read_video(p2)[0]
        story = [label(f, f"{key}: turn 1", f"t={i}") for i, f in enumerate(a)]
        story += [label(a[-1], f"{key}: turn 1 last frame -> turn 2 start", "")] * 8
        story += [label(f, f"{key}: turn 2", f"t={i}") for i, f in enumerate(b)]
        write_video(os.path.join(out, f"topic2_story_{key}.mp4"), [even(f) for f in story], 12)
    print(f"[review] written to {out}")


if __name__ == "__main__":
    main()
