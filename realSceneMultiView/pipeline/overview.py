"""Overview videos and contact sheets.
compare  <root> <ffmpeg> <frames_root>: per scene side-by-side mp4 (0 deg | +12 deg), compare_overview.jpg
         (photo | 0 deg first/last | +12 deg first/last, generated region outlined faintly)
multi    <root> <ffmpeg> <frames_root>: per scene multi-view grid mp4 (every view_*), multiview_<scene>.mp4
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

mode, root, ffmpeg, frames_root = sys.argv[1], Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])


def label(img, text, y=22):
    for c, th in (((0, 0, 0), 4), ((255, 255, 255), 1)):
        cv2.putText(img, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, .55, c, th, cv2.LINE_AA)
    return img


def fit(img, size):
    w, h = size; s = min(w / img.shape[1], h / img.shape[0])
    small = cv2.resize(img, (int(img.shape[1] * s), int(img.shape[0] * s)), interpolation=cv2.INTER_AREA)
    tile = np.full((h, w, 3), 40, np.uint8); y, x = (h - small.shape[0]) // 2, (w - small.shape[1]) // 2
    tile[y:y + small.shape[0], x:x + small.shape[1]] = small
    return tile


def outline(img, mask):
    if mask is None or not mask.any(): return img
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    over = img.copy(); cv2.drawContours(over, cs, -1, (255, 255, 255), 1)
    return cv2.addWeighted(over, .55, img, .45, 0)


def frames(vd):
    return sorted((frames_root / vd.parent.name / vd.name).glob('*.png'))


def tag(vd):
    c = json.loads((vd / 'check.json').read_text()) if (vd / 'check.json').exists() else {}
    f = json.loads((vd / 'fill.json').read_text()) if (vd / 'fill.json').exists() else {}
    v = json.loads((vd / 'view.json').read_text())
    return f"{v['angle']:+.0f}deg gen {100 * v['hole_fraction']:.1f}% fill:{f.get('result', '-')} video:{c.get('result', '-')}"


def encode(tmp, mp4):
    subprocess.run([ffmpeg, '-y', '-v', 'error', '-framerate', '15', '-i', str(tmp / '%03d.png'), '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2',
                    '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(mp4)], check=True)


scenes = sorted(root.glob('*_*'))
if mode == 'compare':
    T = (560, 360); rows = []
    for sc in scenes:
        a, b = sc / 'view_+00', sc / 'view_+12'
        fa, fb = frames(a), frames(b)
        if not fa or not fb: continue
        ma = cv2.imread(str(a / 'filled_mask.png'), 0) > 0; mb = cv2.imread(str(b / 'filled_mask.png'), 0) > 0
        tmp = root / 'tmp_compare' / sc.name; tmp.mkdir(parents=True, exist_ok=True)
        for i in range(max(len(fa), len(fb))):
            A = label(fit(outline(cv2.imread(str(fa[min(i, len(fa) - 1)])), ma), T), f'{sc.name} original view  ' + tag(a))
            B = label(fit(outline(cv2.imread(str(fb[min(i, len(fb) - 1)])), mb), T), tag(b))
            cv2.imwrite(str(tmp / f'{i:03d}.png'), np.hstack([A, B]))
        encode(tmp, sc / 'compare_0_vs_12.mp4')
        photo = cv2.imread(str(a / 'photo_window.png'))
        cmp_ = json.loads((a / 'view.json').read_text())['source_comparison']
        t = (400, 260)
        rows.append(np.hstack([label(fit(photo, t), f'{sc.name} photo (same window)'),
                               label(fit(outline(cv2.imread(str(fa[0])), ma), t), f"0deg f0  |d|={cmp_['mean_abs']:.1f} >8:{100 * cmp_['frac_gt8']:.1f}%"),
                               label(fit(outline(cv2.imread(str(fa[-1])), ma), t), '0deg last'),
                               label(fit(outline(cv2.imread(str(fb[0])), mb), t), '+12deg f0'),
                               label(fit(outline(cv2.imread(str(fb[-1])), mb), t), '+12deg last')]))
    cv2.imwrite(str(root / 'compare_overview.jpg'), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
else:
    T = (420, 270)
    for sc in scenes:
        vds = sorted(sc.glob('view_*'), key=lambda p: int(p.name[5:]))
        vds = [v for v in vds if frames(v)]
        if not vds: continue
        fl = {v: frames(v) for v in vds}; masks = {v: cv2.imread(str(v / 'filled_mask.png'), 0) > 0 for v in vds}
        cols = 3; rows_n = int(np.ceil(len(vds) / cols))
        tmp = root / 'tmp_multi' / sc.name; tmp.mkdir(parents=True, exist_ok=True)
        for i in range(max(len(x) for x in fl.values())):
            tiles = [label(fit(outline(cv2.imread(str(fl[v][min(i, len(fl[v]) - 1)])), masks[v]), T), f'{sc.name} ' + tag(v)) for v in vds]
            tiles += [np.full((T[1], T[0], 3), 40, np.uint8)] * (rows_n * cols - len(tiles))
            cv2.imwrite(str(tmp / f'{i:03d}.png'), np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows_n)]))
        encode(tmp, sc / f'multiview_{sc.name}.mp4')
        print(sc.name, 'multiview', len(vds), flush=True)
