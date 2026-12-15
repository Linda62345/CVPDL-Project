"""雙箭頭結果縮圖：每支影片 3x3（第 0,10,...,80 幀），第 0 幀畫綠色=A 目標力、橘色=B 目標力、黃圈=母球。
輸出 results/sheets/<cap>/<scene>_dual_<cap>.jpg；只讀 outputs/。"""
import csv, json, math, os, cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
FR = [0, 10, 20, 30, 40, 50, 60, 70, 80]
for cap in ["goal", "order"]:
    od = f"{HERE}/results/sheets/{cap}"; os.makedirs(od, exist_ok=True)
    for line in open(f"{HERE}/outputs/{cap}/timings.jsonl"):
        e = json.loads(line)
        if e.get("event") != "video": continue
        tag = os.path.basename(e["csv"])[:-4]
        rows = list(csv.DictReader(open(e["csv"])))
        vc = cv2.VideoCapture(e["video"]); n = int(vc.get(cv2.CAP_PROP_FRAME_COUNT)); tiles = []
        for i in FR:
            vc.set(cv2.CAP_PROP_POS_FRAMES, min(i, n - 1)); ok, f = vc.read()
            if not ok: f = np.zeros((480, 832, 3), np.uint8)
            if i == 0:
                for r, col in zip(rows, [(0, 255, 0), (0, 160, 255)]):
                    x, y = float(r["target_coordx"]), 480 - float(r["target_coordy"]); a = math.radians(float(r["target_indirect_force_angle"]))
                    cv2.arrowedLine(f, (int(x), int(y)), (int(x + 120*math.cos(a)), int(y - 120*math.sin(a))), col, 4, tipLength=0.25)
                px, py = float(rows[0]["projectile_coordx"]), 480 - float(rows[0]["projectile_coordy"])
                cv2.circle(f, (int(px), int(py)), 22, (0, 255, 255), 3)
            cv2.putText(f, f"t={i}", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
            tiles.append(cv2.resize(f, (416, 240)))
        cv2.imwrite(f"{od}/{tag}.jpg", np.vstack([np.hstack(tiles[r*3:r*3+3]) for r in range(3)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(tag, n, e["sec"])
