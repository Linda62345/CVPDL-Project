"""每支影片取 6 幀排成一列，每個場景一張圖（列 = 條件），給人快速檢查。
輸出：results/strips/<場景>.jpg
用法：goal-force/venv/bin/python twoGoal/experiments/07_plan_v2/make_strips.py"""
import glob, os
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
FR = [0, 12, 24, 36, 50, 70]
for sd in sorted(glob.glob(os.path.join(HERE, "outputs", "pool*"))):
    rows = []
    for tag in ("B2v2", "B2naive"):
        for v in sorted(glob.glob(os.path.join(sd, tag, "*seed_0.mp4"))):
            cap = cv2.VideoCapture(v); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fs = []
            for f in FR:
                cap.set(cv2.CAP_PROP_POS_FRAMES, min(f, n - 1)); ok, im = cap.read()
                im = cv2.resize(im, (416, 240)); cv2.putText(im, f"{tag} f{f}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2); fs.append(im)
            rows.append(np.hstack(fs))
    if rows:
        cv2.imwrite(os.path.join(HERE, "results", "strips", os.path.basename(sd) + ".jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 80])
        print(os.path.basename(sd), len(rows))
