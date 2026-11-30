"""把 baseline 每支影片做成 3x3 縮圖（第 0,10,...,80 幀），輸出到 results/sheets/<cap>/<scene>_<arrow>.jpg。
第 0 幀上畫出目標力箭頭（紅色）與要打的球位置。只讀 outputs/，不改它。"""
import json, os, math, cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
FR = [0, 10, 20, 30, 40, 50, 60, 70, 80]
for cap in ["goal", "order"]:
    od = f"{HERE}/results/sheets/{cap}"; os.makedirs(od, exist_ok=True)
    for line in open(f"{HERE}/outputs/{cap}/timings.jsonl"):
        e = json.loads(line)
        if e.get("event") != "video": continue
        tag = os.path.basename(e["csv"])[:-4]           # pool1_arrowA_goal
        import csv as _c
        row = next(_c.DictReader(open(e["csv"])))
        cap_ = cv2.VideoCapture(e["video"]); frames = []
        n = int(cap_.get(cv2.CAP_PROP_FRAME_COUNT))
        for i in FR:
            cap_.set(cv2.CAP_PROP_POS_FRAMES, min(i, n - 1)); ok, f = cap_.read()
            if not ok: f = np.zeros((480, 832, 3), np.uint8)
            f = f.copy()
            if i == 0:
                x, y = float(row["target_coordx"]), 480 - float(row["target_coordy"])
                a = math.radians(float(row["target_indirect_force_angle"])); L = 120
                cv2.arrowedLine(f, (int(x), int(y)), (int(x + L*math.cos(a)), int(y - L*math.sin(a))), (0, 0, 255), 4, tipLength=0.25)
                px, py = float(row["projectile_coordx"]), 480 - float(row["projectile_coordy"])
                cv2.circle(f, (int(px), int(py)), 22, (0, 255, 255), 3)
            cv2.putText(f, f"t={i}", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
            frames.append(cv2.resize(f, (416, 240)))
        grid = np.vstack([np.hstack(frames[r*3:r*3+3]) for r in range(3)])
        cv2.imwrite(f"{od}/{tag}.jpg", grid, [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(tag, n)
