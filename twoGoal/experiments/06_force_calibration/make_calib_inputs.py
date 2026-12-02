"""
力道校準（research_plan_v4 第 2 步）：同一個場景只改力道，量影片裡球實際走多遠，得到「Goal Force 力道 → 影片中的移動距離」曲線。

- 場景：pool4、pool7（規劃路徑不需要碰邊）。圖片、球的位置沿用 05_plan_to_video。
- direct：母球上的直接力，方向 = 05 B2 規劃的推法，力道 30 / 100 / 200 / 300 / 400。
- goal：A 球上的目標力，方向 = 05 B1 規劃的 A 方向，力道 60 / 200 / 400。
- caption 固定、不寫方向，避免文字影響移動距離。
用法：goal-force/venv/bin/python twoGoal/experiments/06_force_calibration/make_calib_inputs.py
"""
import csv, os, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "05_plan_to_video", "data")
DATA = os.path.join(HERE, "data")
SCENES = ["pool4", "pool7"]
F_DIRECT = [30, 100, 200, 300, 400]
F_GOAL = [60, 200, 400]
CAPTION = "A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static."


def main():
    os.makedirs(os.path.join(DATA, "images"), exist_ok=True)
    out = []
    for s in SCENES:
        b1 = next(csv.DictReader(open(os.path.join(SRC, f"{s}_B1.csv"))))
        b2 = next(csv.DictReader(open(os.path.join(SRC, f"{s}_B2.csv"))))
        shutil.copy(os.path.join(SRC, "images", b1["image"]), os.path.join(DATA, "images", b1["image"]))
        for F in F_DIRECT:
            r = dict(b2, projectile_force_magnitude=F, caption=CAPTION)
            out.append((f"{s}_direct_F{F}", r))
        for F in F_GOAL:
            r = dict(b1, target_indirect_force_magnitude=F, caption=CAPTION)
            out.append((f"{s}_goal_F{F}", r))
    for tag, r in out:
        with open(os.path.join(DATA, f"{tag}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(r.keys())); w.writeheader(); w.writerow(r)
        print(tag, r["projectile_force_angle"], r["projectile_force_magnitude"], r["target_indirect_force_angle"], r["target_indirect_force_magnitude"])


if __name__ == "__main__":
    main()
