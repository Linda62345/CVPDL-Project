"""
簡報用的短版：每個場景挑 4 個關鍵設定，2x2 同時播放（success_progression_<場景>.mp4 太長，12/07）。
- 每格上方標籤：實驗、條件、給模型的力、結果。成功一定是使用者確認過的；標籤只寫 SUCCESS / FAIL（使用者 12/07 要求不標是否人工確認）。
- 每個場景：標題卡 2 秒 + 4 格同步播放 2 次（每次 81 幀 + 停 1 秒）≈ 15 秒。
- 舊的 success_progression_*.mp4 不動。
輸出：success_grid_<場景>.mp4、success_grid.mp4（全部接在一起）
用法：goal-force/venv/bin/python twoGoal/experiments/compilation/make_grid.py
"""
import json, os
import cv2, imageio, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
rows = json.load(open(os.path.join(EXP, "08_verify_loop", "results", "rescore_all.json")))
TW, TH, BAR, GAP, FPS = 768, 443, 64, 6, 15
F_T, F_S, F_BIG, F_MID = (ImageFont.load_default(size=s) for s in (24, 19, 40, 26))

# (場景, 說明, [(實驗, 條件, seed, 標籤)])
PICK = [
    ("pool8", "Chain: C -> A red -> B yellow, goal A 215 deg, B 215 deg", [
        ("01", "arrowA_order", 0, "01  one goal dot on A"),
        ("02", "dual_goal", 0, "02  goal dots on A and B"),
        ("02", "dual_order", 0, "02  goal dots on A and B, caption: order"),
        ("05", "B2", 0, "05  planner -> DIRECT push on cue ball")]),
    ("pool7", "Chain: C -> A yellow -> B red, goal A 160 deg, B 160 deg", [
        ("05", "B1", 0, "05  planner -> goal dot on A"),
        ("10", "L", 0, "10  learned planner (cue ball changes color)"),
        ("11", "capgeneric", 0, "11  same push as 10, caption WITHOUT directions"),
        ("11", "pair", 0, "11  same push, B arrow changed")]),
    ("pool4", "Carom: C -> A blue, then C -> B yellow, goal A 352 deg, B 82 deg", [
        ("02", "dual_order", 0, "02  goal dots on A and B (no planner)"),
        ("05", "B2", 0, "05  planner -> DIRECT push on cue ball"),
        ("07", "B1v2", 0, "07  planner v2 -> goal dot on A, seed 0"),
        ("07", "B1v2", 2, "07  planner v2 -> goal dot on A, seed 2")]),
    ("pool2", "Carom: C -> A red, then C -> B green, goal A 29 deg, B 119 deg", [
        ("02", "dual_order", 0, "02  goal dots on A and B (no planner)"),
        ("07", "B2naive", 0, "07  DIRECT push, aim at A's center"),
        ("10", "L", 0, "10  learned planner -> DIRECT push"),
        ("11", "pair", 0, "11  GF world model, B arrow changed")]),
    ("pool5", "Chain: C -> A brown -> B teal, goal A 31 deg, B 28 deg", [
        ("02", "dual_order", 0, "02  goal dots on A and B (no planner)"),
        ("07", "B2v2", 0, "07  planner v2 -> DIRECT push"),
        ("09", "B2alt", 0, "09  push for nearest feasible goal"),
        ("09", "B2orig", 1, "09  best-effort push, original goal")]),
]


def find(sc, e, c, s, angle=None):
    m = [r for r in rows if r["scene"] == sc and r["exp"] == e and r["cond"] == c and r["seed"] == s]
    m = [r for r in m if r["user"] or not r["final"]]   # 自動判斷只接受失敗；成功一定要使用者確認過
    if angle is not None:
        m = [r for r in m if f"prj_angle_{angle}_" in r["file"]]
    assert m, (sc, e, c, s)
    return m[0]


def force_text(f):
    import re
    num = lambda p: (float(g.group(1)) if (g := re.search(p, f)) else -1)
    pf, pa, tf, ta = num(r"prj_force_(-?[\d.]+)"), num(r"prj_angle_(-?[\d.]+)"), num(r"tgt_indirect_force_(-?[\d.]+)"), num(r"tgt_indirect_angle_(-?[\d.]+)")
    if pf > 0:
        return f"model input: direct push on cue ball, {pa:g} deg"
    s = f"model input: goal dot {ta:g} deg"
    return s + ("  + 2nd goal dot" if "goal2_" in f else "")


def tile(r, label):
    f = os.path.join(EXP, r["file"]); wp = f[:-4] + "-with-prompt.mp4"
    cap = cv2.VideoCapture(wp if os.path.exists(wp) else f)
    ok = r["final"]; badge, col = ("SUCCESS", (60, 200, 90)) if ok else ("FAIL", (220, 70, 70))
    bar = Image.new("RGB", (TW, BAR), (20, 20, 28)); d = ImageDraw.Draw(bar)
    d.text((10, 6), label, font=F_T, fill=(240, 240, 240))
    d.text((10, 36), force_text(r["file"]), font=F_S, fill=(175, 175, 190))
    bw = d.textlength(badge, font=F_T) + 20
    d.rectangle([TW - bw - 8, 32, TW - 8, 60], fill=col); d.text((TW - bw + 2, 33), badge, font=F_T, fill=(15, 15, 15))
    bar = np.asarray(bar); out = []
    while True:
        okf, im = cap.read()
        if not okf:
            break
        out.append(np.vstack([bar, cv2.cvtColor(cv2.resize(im, (TW, TH)), cv2.COLOR_BGR2RGB)]))
    return out


GW, GH = 2 * TW + GAP, 2 * (TH + BAR) + GAP


def card(lines, sizes, frames):
    im = Image.new("RGB", (GW, GH), (20, 20, 28)); d = ImageDraw.Draw(im); y = GH // 2 - 90
    for t, f in zip(lines, sizes):
        d.text((80, y), t, font=f, fill=(235, 235, 235)); y += f.size + 24
    return [np.asarray(im)] * frames


allf = []
for sc, desc, picks in PICK:
    tiles = [tile(find(sc, e, c, s), lab) for e, c, s, lab in picks]
    n = max(len(t) for t in tiles); hold = FPS
    tiles = [t + [t[-1]] * (n + hold - len(t)) for t in tiles]
    grid = []
    for i in range(n + hold):
        g = np.full((GH, GW, 3), 20, np.uint8)
        for k, t in enumerate(tiles):
            y, x = (k // 2) * (TH + BAR + GAP), (k % 2) * (TW + GAP)
            g[y:y + TH + BAR, x:x + TW] = t[i]
        grid.append(g)
    n_ok = sum(find(sc, e, c, s)["final"] for e, c, s, _ in picks)
    fr = card([sc, desc, f"4 settings, played together twice ({n_ok} successful)",
               "Arrows in first frames: red = direct push, green / orange = goal dots on A / B"],
              [F_BIG, F_MID, F_MID, F_MID], 2 * FPS) + grid + grid
    one = os.path.join(HERE, f"success_grid_{sc}.mp4")
    imageio.mimwrite(one, fr, fps=FPS, quality=7, macro_block_size=2)
    print(sc, round(len(fr) / FPS, 1), "sec ->", one, flush=True)
    allf += fr
imageio.mimwrite(os.path.join(HERE, "success_grid.mp4"), allf, fps=FPS, quality=7, macro_block_size=2)
print("all", round(len(allf) / FPS, 1), "sec")
