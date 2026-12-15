"""dual_new_prompt、B1、B2 結果的 3x3 縮圖（第 0,10,...,80 幀）。只讀 outputs/。
第 0 幀標記：綠=第 1 列目標力、橘=第 2 列目標力、洋紅=直接力（畫在母球上）、黃圈=母球。
輸出：<實驗資料夾>/results/sheets/<tag>.jpg
用法：goal-force/venv/bin/python twoGoal/experiments/05_plan_to_video/make_sheets_all.py"""
import csv, json, math, os, cv2, numpy as np
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FR = [0, 10, 20, 30, 40, 50, 60, 70, 80]
RUNS = [(f"{P}/03_dual_new_prompt", "outputs"), (f"{P}/05_plan_to_video", "outputs/B1"), (f"{P}/05_plan_to_video", "outputs/B2")]
def arrow(f, x, y, a, col):
    a = math.radians(a); cv2.arrowedLine(f, (int(x), int(y)), (int(x + 120*math.cos(a)), int(y - 120*math.sin(a))), col, 4, tipLength=0.25)
for root, sub in RUNS:
    tl = f"{root}/{sub}/timings.jsonl"
    if not os.path.exists(tl): continue
    od = f"{root}/results/sheets"; os.makedirs(od, exist_ok=True)
    for line in open(tl):
        e = json.loads(line)
        if e.get("event") != "video": continue
        # timings.jsonl 存的是絕對路徑；搬過資料夾後改用檔名重新對到目前位置
        e["csv"] = f"{root}/data/{os.path.basename(e['csv'])}"; e["video"] = f"{root}/{sub}/{os.path.basename(e['video'])}"
        tag = os.path.basename(e["csv"])[:-4]; rows = list(csv.DictReader(open(e["csv"])))
        vc = cv2.VideoCapture(e["video"]); n = int(vc.get(cv2.CAP_PROP_FRAME_COUNT)); tiles = []
        for i in FR:
            vc.set(cv2.CAP_PROP_POS_FRAMES, min(i, n - 1)); ok, f = vc.read()
            if not ok: f = np.zeros((480, 832, 3), np.uint8)
            if i == 0:
                px, py = float(rows[0]["projectile_coordx"]), 480 - float(rows[0]["projectile_coordy"])
                cv2.circle(f, (int(px), int(py)), 22, (0, 255, 255), 3)
                for r, col in zip(rows, [(0, 255, 0), (0, 160, 255)]):
                    if float(r["target_indirect_force_magnitude"]) > 0:
                        arrow(f, float(r["target_coordx"]), 480 - float(r["target_coordy"]), float(r["target_indirect_force_angle"]), col)
                    if float(r["projectile_force_magnitude"]) > 0:
                        arrow(f, px, py, float(r["projectile_force_angle"]), (255, 0, 255))
            cv2.putText(f, f"t={i}", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
            tiles.append(cv2.resize(f, (416, 240)))
        cv2.imwrite(f"{od}/{tag}.jpg", np.vstack([np.hstack(tiles[r*3:r*3+3]) for r in range(3)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(tag)
