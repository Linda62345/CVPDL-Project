"""
E4 圖：每個場景「一桿做得到的 (A 方向, B 方向)」區域，和使用者目標、替代目標的位置。
輸出 previews/feasible_sets.png
用法：goal-force/venv/bin/python twoGoal/experiments/09_alt_goal/plot_feasible.py
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import make_alt_goal as m  # noqa: E402
# 用 PIL 畫（環境裡沒有 matplotlib，不另外安裝）
BLUE, BLUE_L, ORANGE, AQUA, INK, GRID, AX = "#257de0", "#9dc8f7", "#f47230", "#00b894", "#333333", "#e5e5e5", "#999999"
PW, PH, ML, MB, MT, MR = 330, 330, 52, 40, 34, 14   # 每格大小、邊界


def font(sz, bold=False):
    try:
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf", sz)
    except OSError:
        return ImageFont.load_default()


def star(d, x, y, r, fill):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45; t = np.pi / 2 + k * np.pi / 5
        pts.append((x + rr * np.cos(t), y - rr * np.sin(t)))
    d.polygon(pts, fill=fill, outline="white", width=2)


def main():
    summ = {s["name"]: s for s in json.load(open(os.path.join(m.EXP, "01_baseline", "scenes_summary.json")))}
    alts = {a["scene"]: a for a in json.load(open(os.path.join(HERE, "alt_goals.json")))}
    cw, ch = ML + PW + MR, MT + PH + MB
    img = Image.new("RGB", (cw * 4, ch * 2 + 90), "white"); d = ImageDraw.Draw(img)
    f, fs, ft = font(13), font(11), font(15, True)
    d.text((10, 8), "One-shot feasible goal pairs (no cushions, video-scale physics)", fill=INK, font=font(17, True))
    for i, name in enumerate(m.v2.NAMES):
        ox, oy = (i % 4) * cw + ML, (i // 4) * ch + MT + 30
        X = lambda a: ox + a / 360 * PW; Y = lambda b: oy + PH - b / 360 * PH
        for t in range(0, 361, 90):
            d.line([X(t), oy, X(t), oy + PH], fill=GRID); d.line([ox, Y(t), ox + PW, Y(t)], fill=GRID)
            d.text((X(t) - 8, oy + PH + 4), str(t), fill="#666666", font=fs); d.text((ox - 28, Y(t) - 7), str(t), fill="#666666", font=fs)
        d.rectangle([ox, oy, ox + PW, oy + PH], outline=AX)
        a = alts[name]; S = m.simulate(name, summ); ok = m.valid_mask(S); rob = m.robust_mask(S, ok)
        for sel, col in ((ok & ~rob, BLUE_L), (rob, BLUE)):
            for x, y in zip(S["dirA"][sel], S["dirB"][sel]):
                d.ellipse([X(x) - 2.5, Y(y) - 2.5, X(x) + 2.5, Y(y) + 2.5], fill=col)
        g = a.get("generate")
        if g and not a["user_feasible"]:
            q = a[g]
            d.line([X(a["goal_A"]), Y(a["goal_B"]), X(q["alt_A"]), Y(q["alt_B"])], fill=INK, width=1)
            x, y = X(q["alt_A"]), Y(q["alt_B"]); d.polygon([(x, y - 8), (x + 8, y), (x, y + 8), (x - 8, y)], fill=AQUA, outline="white", width=2)
        star(d, X(a["goal_A"]), Y(a["goal_B"]), 11, ORANGE)
        status = "feasible as given" if a["user_feasible"] else ("alternative found" if g else "no one-shot solution")
        d.text((ox, oy - 24), f"{name}: {status}", fill=INK, font=ft)
        if i // 4 == 1:
            d.text((ox + PW / 2 - 70, oy + PH + 20), "A direction (deg)", fill=INK, font=f)
        if i % 4 == 0:
            d.text((ox - 50, oy - 24 + 0), "", fill=INK, font=f)
            txt = Image.new("RGBA", (140, 18), (255, 255, 255, 0)); ImageDraw.Draw(txt).text((0, 0), "B direction (deg)", fill=INK, font=f)
            txt = txt.rotate(90, expand=True); img.paste(txt, (ox - 50, int(oy + PH / 2 - 70)), txt)
    ly = ch * 2 + 50; lx = 60
    for kind, col, lab in (("dot", BLUE_L, "feasible (not robust)"), ("dot", BLUE, "feasible & robust (push ±1°)"),
                           ("star", ORANGE, "user goal"), ("dia", AQUA, "alternative goal")):
        if kind == "dot":
            d.ellipse([lx - 4, ly - 4, lx + 4, ly + 4], fill=col)
        elif kind == "star":
            star(d, lx, ly, 10, col)
        else:
            d.polygon([(lx, ly - 8), (lx + 8, ly), (lx, ly + 8), (lx - 8, ly)], fill=col)
        d.text((lx + 14, ly - 8), lab, fill=INK, font=f); lx += 330
    img.save(os.path.join(HERE, "previews", "feasible_sets.png"))


if __name__ == "__main__":
    main()
