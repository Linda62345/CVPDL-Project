"""
把一組配對案例畫成好讀的說明圖：2 列（B 箭頭版本 1 / 版本 2）× 2 欄（只看 A / 共同規劃）。
每格畫：起始球位、白球的推法（粗白箭頭）、三顆球的路徑、碰撞點（編號）、
目標箭頭（虛線）和實際被推的方向（實線），以及是否成功。
用法：goal-force/venv/bin/python twoGoal/experiments/04_planner_sim/draw_explain.py [pair編號]
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from billiards2d import Sim, ang, adiff, R, TABLE  # noqa: E402
from planner import TAU  # noqa: E402

S, PAD, TOP = 380, 30, 70
W, H = TABLE
COL = {"C": (255, 255, 255), "A": (235, 60, 60), "B": (70, 140, 255)}
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
    FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
except OSError:
    F = FB = FS = ImageFont.load_default()


def arrow(d, p, th, L, col, w=4, dash=False):
    u = np.radians(th); q = (p[0] + L * np.cos(u), p[1] - L * np.sin(u))
    if dash:
        for k in range(0, int(L), 14):
            a = (p[0] + k * np.cos(u), p[1] - k * np.sin(u)); b = (p[0] + min(k + 8, L) * np.cos(u), p[1] - min(k + 8, L) * np.sin(u))
            d.line([a, b], fill=col, width=w)
    else:
        d.line([p, q], fill=col, width=w)
    for h in (150, -150):
        v = np.radians(th + h); d.line([q, (q[0] + 16 * np.cos(v), q[1] - 16 * np.sin(v))], fill=col, width=w)


def panel(img, ox, oy, pos, thA, thB, a, s, title):
    d = ImageDraw.Draw(img)
    P = lambda x, y: (ox + PAD + x * S, oy + TOP + (H - y) * S)
    res = Sim().run(pos, 0, [a], [s], record_traj=True, traj_every=2)
    tr = res["traj"][:, 0]
    d.rectangle([P(0, H), P(W, 0)], fill=(25, 110, 60), outline=(100, 60, 25), width=8)
    names = ["C", "A", "B"]
    for b, n in enumerate(names):  # 路徑
        d.line([P(*tr[t, b]) for t in range(len(tr))], fill=COL[n], width=3)
    rr = R * S * 1.3
    for b, n in enumerate(names):  # 起點（空心＋字母）與停點（實心小點）
        x, y = P(*pos[b]); d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=COL[n], width=4)
        d.text((x + rr + 3, y - rr - 18), n, fill=COL[n], font=FB, stroke_width=2, stroke_fill="black")
        x2, y2 = P(*tr[-1, b]); d.ellipse([x2 - 5, y2 - 5, x2 + 5, y2 + 5], fill=COL[n])
    arrow(d, P(*pos[0]), a, 25 + 30 * s, (255, 255, 255), w=7)  # 推法
    # 碰撞點（依時間編號）
    for k, (t, i, j) in enumerate(res["order"][0][:4]):
        step = min(int(round(t / 0.002 / 2)), len(tr) - 1)
        mid = (tr[step, i] + tr[step, j]) / 2; x, y = P(*mid)
        d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(255, 220, 0), outline="black")
        d.text((x - 5, y - 10), str(k + 1), fill="black", font=FS)
    ok = []
    for b, th in ((1, thA), (2, thB)):
        x, y = P(*pos[b])
        arrow(d, (x, y), th, 75, (255, 230, 0), w=4, dash=True)       # 目標
        J = res["first_J"][0, b]
        if np.linalg.norm(J) >= 0.05:
            aj = ang(J[0], J[1]); arrow(d, (x, y), aj, 75, (255, 110, 200), w=4)  # 實際
            ok.append(adiff(aj, th) <= TAU)
        else:
            ok.append(False)
    mark = lambda v: "OK" if v else "X"
    both = all(ok)
    d.text((ox + PAD, oy + 8), title, fill="black", font=FB)
    d.text((ox + PAD, oy + 36), f"push {a:.0f} deg, power {s}   |   A: {mark(ok[0])}   B: {mark(ok[1])}   ->  "
           f"{'BOTH GOALS MET' if both else 'FAILED'}", fill=(0, 140, 0) if both else (200, 0, 0), font=F)


def main(pi=0):
    d = json.load(open(os.path.join(HERE, "out", "results.json")))
    pr = d["pairs"][pi]; pos = np.array(pr["pos"])
    cw, ch = int(W * S) + 2 * PAD, int(H * S) + TOP + 2 * PAD
    legend_h = 120
    img = Image.new("RGB", (cw * 2, ch * 2 + legend_h), "white")
    for vi in (0, 1):
        for ci, pl in enumerate(["first", "joint"]):
            r = next(x for x in d["rows"] if x["pair"] == pi and x["version"] == vi and x["planner"] == pl)
            name = "Planner: only look at A" if pl == "first" else "Planner: joint (A and B together)"
            panel(img, ci * cw, vi * ch, pos, pr["thA"], pr["thB"][vi], r["angle"], r["speed"],
                  f"B-arrow version {vi + 1}  |  {name}")
    dd = ImageDraw.Draw(img); y0 = ch * 2 + 10
    items = [("C = cue ball (white), A = red target, B = blue target. Hollow circle = start, small dot = where it stops.", (0, 0, 0)),
             ("Thick white arrow = how the planner pushes the cue ball.   Lines = paths of the balls.", (0, 0, 0)),
             ("Yellow numbered dots = collisions in time order.   Yellow dashed arrow = GOAL direction for A / B.", (150, 120, 0)),
             ("Pink solid arrow = direction the ball was ACTUALLY pushed when first hit. Success = pink within 15 deg of yellow.", (200, 60, 150))]
    for k, (t, c) in enumerate(items):
        dd.text((PAD, y0 + k * 26), t, fill=c, font=F)
    out = os.path.join(HERE, "out", f"explain_pair{pi}.png"); img.save(out); print(out)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
