"""開會用：背景走樣隨回合累積（直接接續 vs 第一層），seed 0，2×2 小圖、共用 y 軸。純 PIL（環境沒有 matplotlib）。
  python plot_turns.py → review/meeting/11_走樣隨回合累積.png
"""
import os
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "review", "meeting", "11_走樣隨回合累積.png")
# 第 1 回合兩版同一支影片；之後：直接接續、第一層（沒動區域用 5 個回合所有 seed 0 影片定義）
DATA = [("撞球＋骨牌", 0.90, [3.04, 6.98, 10.55, 13.60], [3.35, 4.67, 4.91, 5.11]),
        ("西洋棋", 4.24, [7.03, 10.28, 13.19, 14.71], [6.21, 8.32, 9.51, 10.71]),
        ("網球", 9.24, [9.72, 10.27, 10.86, 11.74], [9.91, 9.73, 10.10, 11.56]),
        ("哈密瓜", 1.95, [5.04, 8.89, 12.52, 14.04], [2.09, 2.59, 2.63, 2.11])]
SURF, INK, INK2, GRID = (252, 252, 251), (11, 11, 11), (82, 81, 78), (228, 227, 222)
GRAY, GREEN = (122, 121, 116), (0, 131, 0)
S = 2  # 2× 解析度
f = lambda sz, b=False: ImageFont.truetype(FB if b else FONT, sz * S)
PW, PH, ML, MR, MT, MB = 460, 300, 52, 96, 44, 44
W, H = PW * 2 + 40, PH * 2 + 150
im = Image.new("RGB", (W * S, H * S), SURF)
d = ImageDraw.Draw(im)
d.text((20 * S, 14 * S), "背景走樣隨回合累積（越低越好，seed 0）", font=f(22, True), fill=INK)
# 圖例（兩條線的樣式）
lx, ly = 20, 54
for lab, col, dash in [("直接接續（Goal Force 原版）", GRAY, True), ("第一層記憶（我們的做法）", GREEN, False)]:
    if dash:
        for x in range(0, 34, 10):
            d.line([((lx + x) * S, (ly + 10) * S), ((lx + min(x + 6, 34)) * S, (ly + 10) * S)], fill=col, width=3 * S)
        d.rectangle([(lx + 13) * S, (ly + 6) * S, (lx + 21) * S, (ly + 14) * S], fill=col)
    else:
        d.line([(lx * S, (ly + 10) * S), ((lx + 34) * S, (ly + 10) * S)], fill=col, width=3 * S)
        d.ellipse([(lx + 13) * S, (ly + 6) * S, (lx + 21) * S, (ly + 14) * S], fill=col)
    d.text(((lx + 42) * S, (ly - 2) * S), lab, font=f(15), fill=INK2)
    lx += 330
YMAX = 16
for k, (name, t1, dr, l1) in enumerate(DATA):
    ox, oy = 20 + (k % 2) * (PW + 20), 90 + (k // 2) * (PH + 10)
    x0, x1, y0, y1 = ox + ML, ox + PW - MR, oy + MT, oy + PH - MB
    X = lambda i: x0 + (x1 - x0) * i / 4
    Y = lambda v: y1 - (y1 - y0) * v / YMAX
    d.text((ox * S, (oy + 6) * S), name, font=f(17, True), fill=INK)
    for v in range(0, YMAX + 1, 4):
        d.line([(x0 * S, Y(v) * S), (x1 * S, Y(v) * S)], fill=GRID, width=S)
        d.text(((x0 - 8) * S, Y(v) * S), str(v), font=f(12), fill=INK2, anchor="rm")
    for i in range(5):
        d.text((X(i) * S, (y1 + 8) * S), f"第 {i + 1} 回合", font=f(12), fill=INK2, anchor="mt")
    ends = []
    for vals, col, dash in [(dr, GRAY, True), (l1, GREEN, False)]:
        pts = [(X(i), Y(v)) for i, v in enumerate([t1] + vals)]
        for (a, b), (c, e) in zip(pts, pts[1:]):
            if dash:
                n = 14
                for j in range(0, n, 2):
                    d.line([((a + (c - a) * j / n) * S, (b + (e - b) * j / n) * S),
                            ((a + (c - a) * (j + 1) / n) * S, (b + (e - b) * (j + 1) / n) * S)], fill=col, width=3 * S)
            else:
                d.line([(a * S, b * S), (c * S, e * S)], fill=col, width=3 * S)
        for i, (px, py) in enumerate(pts):
            r = 5
            box = [(px - r) * S, (py - r) * S, (px + r) * S, (py + r) * S]
            d.ellipse([(px - r - 2) * S, (py - r - 2) * S, (px + r + 2) * S, (py + r + 2) * S], fill=SURF)
            (d.rectangle if dash else d.ellipse)(box, fill=col)
        # 直接標最後一點的數值（文字用墨色，不用線的顏色）
        ends.append([pts[-1][0] + 12, pts[-1][1], f"{vals[-1]:.1f}"])
    if abs(ends[0][1] - ends[1][1]) < 20:   # 兩個數值標籤太近就上下推開
        hi, lo = sorted(ends, key=lambda e: e[1]); m = (hi[1] + lo[1]) / 2; hi[1], lo[1] = m - 10, m + 10
    for x, y, t in ends:
        d.text((x * S, y * S), t, font=f(14, True), fill=INK, anchor="lm")
d.text((20 * S, (H - 26) * S), "數字 = 沒動區域和原圖的灰階平均差；第 1 回合兩版相同。圖上每回合 1 支影片；加跑 3 個 seed：第一層較低的組數 第 2 回合 11/15、第 3 回合 12/12、第 4 回合 12/12。",
       font=f(12), fill=INK2)
im.save(OUT)
print("[plot_turns]", OUT)
