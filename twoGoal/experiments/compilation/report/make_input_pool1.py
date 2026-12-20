"""
簡報用：pool1 的輸入圖（使用者的兩支目標箭頭），只用 CPU。
箭頭外觀和 compare17_*.mp4 一樣（make_compare17.py 的 arrow()）：紅色實線箭頭 + 球外紅圈，
線寬 5、圈半徑 26、長度 90、箭頭尖 0.3，不透明度 0.9；整張放大 3 倍，粗細一起放大。
兩組方向（照片座標，0° = 右、90° = 上，逆時針）：
  input_pool1_two_arrows*.png        ：實驗 17 的使用者目標（開侖）θA 221°、θB 348°
  input_pool1_two_arrows_exp01*.png  ：實驗 01 baseline 用的舊目標（接力）θA 353°、θB 353°
每組兩張：有 C/A/B 字的、*_clean 沒有字的。
另外一支箭頭版（只有 A 有箭頭，三顆球都圈起來、標「母球」「A球」「B球」）：
  input_pool1_one_arrow.png（θA 221°）、input_pool1_one_arrow_exp01.png（θA 353°）
用法：goal-force/venv/bin/python make_input_pool1.py
"""
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
CJK = "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"
LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(os.path.dirname(HERE))
IMG = os.path.join(EXP, "11_wm_plan", "data", "images", "pool1.png")
K = 3
C, A, B = (428, 157), (292, 278), (680, 323)
RED = (0, 0, 255)  # BGR
SETS = {"": (221.0, 348.3), "_exp01": (353.4, 353.4)}


def arrow(img, p, ang, alpha=0.9):
    ov = img.copy(); a = np.radians(ang); L = 90 * K
    p = (int(p[0] * K), int(p[1] * K)); q = (int(p[0] + L * np.cos(a)), int(p[1] - L * np.sin(a)))
    cv2.circle(ov, p, 26 * K, RED, 3 * K, cv2.LINE_AA)
    cv2.arrowedLine(ov, p, q, RED, 5 * K, cv2.LINE_AA, tipLength=0.3)
    return cv2.addWeighted(ov, alpha, img, 1 - alpha, 0)


def label(img, p, s, dx, dy):
    org = (int(p[0] * K + dx), int(p[1] * K + dy))
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, 1.0 * K, (0, 0, 0), 6 * K // 2 + 4, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, 1.0 * K, (255, 255, 255), 2 * K, cv2.LINE_AA)


def main():
    img = cv2.imread(IMG); h, w = img.shape[:2]
    base = cv2.resize(img, (w * K, h * K), interpolation=cv2.INTER_LANCZOS4)
    for tag, (tA, tB) in SETS.items():
        im = arrow(arrow(base.copy(), A, tA), B, tB)
        cv2.imwrite(os.path.join(HERE, f"input_pool1_two_arrows{tag}_clean.png"), im)
        for p, s in ((C, "C"), (A, "A"), (B, "B")):
            label(im, p, s, 28 * K, -22 * K)
        cv2.imwrite(os.path.join(HERE, f"input_pool1_two_arrows{tag}.png"), im)
        print(tag or "exp17", tA, tB, im.shape)
        one = arrow(base.copy(), A, tA)
        for p in (C, B):                                   # 母球、B 球：白圈（不加箭頭）
            ov = one.copy(); cv2.circle(ov, (p[0] * K, p[1] * K), 26 * K, (255, 255, 255), 3 * K, cv2.LINE_AA)
            one = cv2.addWeighted(ov, 0.9, one, 0.1, 0)
        pil = Image.fromarray(cv2.cvtColor(one, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(pil)
        fz = ImageFont.truetype(CJK, 34 * K); fl = ImageFont.truetype(LAT, 32 * K)   # 中文字型沒有拉丁字母，分開畫
        for p, s_, col in ((C, "母球", (255, 255, 255)), (A, "A球", (255, 60, 60)), (B, "B球", (255, 255, 255))):
            x, y = p[0] * K + (-105 if p == A else 30) * K, p[1] * K - (70 if p == A else 52) * K   # A球的字放左上，避開箭頭
            for ch in s_:
                f = fl if ch.isascii() else fz
                d.text((x, y + (2 * K if ch.isascii() else 0)), ch, font=f, fill=col, stroke_width=3 * K, stroke_fill=(0, 0, 0))
                x += d.textlength(ch, font=f) + 2 * K
        pil.save(os.path.join(HERE, f"input_pool1_one_arrow{tag}.png"))


if __name__ == "__main__":
    main()
