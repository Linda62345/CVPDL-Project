"""把一個實驗資料夾裡的 *_eval.json 整理成 markdown 表格（summary.md）和對照縮圖（sheet.jpg）。

  python summarize.py <exp_dir>
"""
import glob
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402

COLS = [("n_init", "骨牌數"), ("n_final_ok", "終幀完整"), ("n_final_lost", "終幀消失"),
        ("deform_rate", "倒後變形率↓"), ("rest_deform_rate", "靜止後變形率↓"), ("n_rest_bad", "靜止後壞掉數↓"), ("fall_order_tau", "順序τ↑"), ("fall_time_mae", "倒下時間差↓"),
        ("final_state_agree", "終態一致↑"), ("fallen_pips_final", "倒下區點數↑"),
        ("fallen_sharp_final", "倒下區清晰度↑"), ("fallen_cream_frac_final", "倒下區骨牌色比例↑")]
ORDER = ["orig", "inpaint_only", "fixed_ref", "pose_ref", "pose_hint", "paste", "paste_vace"]


def fmt(v):
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.3f}" if abs(v) < 10 else f"{v:.0f}"
    return str(v)


def main(d):
    evals = {}
    for p in glob.glob(os.path.join(d, "*_eval.json")):
        name = os.path.basename(p)[:-len("_eval.json")]
        evals[name] = json.load(open(p))
    names = sorted(evals, key=lambda n: (ORDER.index(n) if n in ORDER else 99, n))
    lines = ["| 方法 | " + " | ".join(c[1] for c in COLS) + " |", "|---" * (len(COLS) + 1) + "|"]
    for n in names:
        lines.append(f"| {n} | " + " | ".join(fmt(evals[n].get(k)) for k, _ in COLS) + " |")
    md = "\n".join(lines)
    with open(os.path.join(d, "summary.md"), "w") as f:
        f.write(md + "\n")
    print(md)

    # 縮圖：每個方法一列，取 5 個時間點
    rows = []
    for n in names:
        p = os.path.join(d, f"{n}.mp4")
        if not os.path.exists(p):
            continue
        fr, _ = read_video(p)
        idx = np.linspace(0, len(fr) - 1, 5).astype(int)
        row = np.hstack([cv2.resize(fr[i], (416, 240)) for i in idx])
        cv2.putText(row, n, (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        rows.append(row)
    if rows:
        cv2.imwrite(os.path.join(d, "sheet.jpg"), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
    main(sys.argv[1])
