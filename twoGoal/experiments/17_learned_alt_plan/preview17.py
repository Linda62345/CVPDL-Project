"""
17 的輸入預覽（只用 CPU）：每個場景一張 previews/<場景>_input.jpg ＋ 總覽 previews/all_input.jpg。
圖上：
  - 黃色虛線：使用者的 θA（從 A）、θB（從 B）；
  - 青色扇形：目標力 θ 的候選範圍（物理撞得出來的 A 方向 ±30°；pool8、pool1 不限制 = 整圈）；
  - 紅色箭頭：第一輪（乾跑，還沒學）選的目標力 θ（加在 A，唯一給 Goal Force 的力）；
  - 白色細線：規劃的路徑（母球 → A，A 或母球 → B）；橘色箭頭：規劃的 B 方向；
  - 下方：場景類型、角度、順序成功機率、prompt 和完整 caption。
用法：python preview17.py
"""
import os, sys, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bo17 as BO  # noqa: E402
import plan17 as P  # noqa: E402
import seg  # noqa: E402
sys.path.insert(0, os.path.join(EXP, "01_baseline"))
import make_inputs as mi  # noqa: E402

OUT = os.path.join(HERE, "previews"); os.makedirs(OUT, exist_ok=True)
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    FB = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
except OSError:
    F = FB = ImageFont.load_default()


def one(sc):
    S, cs, meta = BO.thetas(sc); c = BO.choose(sc, [], np.random.default_rng(1700))
    img = Image.open(os.path.join(EXP, "11_wm_plan", "data", "images", f"{sc}.png")).convert("RGB")
    W, H = img.size; lines_txt = textwrap.wrap("caption: " + c["caption"], 98)
    pv = Image.new("RGB", (W, H + 170 + 24 * len(lines_txt)), "white"); pv.paste(img, (0, 0)); d = ImageDraw.Draw(pv, "RGBA")
    A, B, C, r = S["A"], S["B"], S["C"], S["r"]
    # 候選範圍（扇形）
    R = 90; ths = np.array([x["th"] for x in cs])
    for th in ths:
        u = P.U(np.array([th]))[0]; d.line([tuple(A), tuple(A + R * u)], fill=(0, 220, 255, 70), width=2)
    # 規劃路徑
    nA = P.U(np.array([c["th"]]))[0]; Pc = A - 2 * r * nA
    d.line([tuple(C), tuple(Pc)], fill=(255, 255, 255), width=2)
    hitter = A if S["kind"] in ("chain", "bank") else Pc
    if c["thB"] is not None and S["kind"] != "bank":
        dB = P.U(np.array([c["thB"]]))[0]; d.line([tuple(hitter), tuple(B - 2 * r * dB)], fill=(255, 255, 255), width=2)
        mi.draw_arrow(d, tuple(B), c["thB"], 70, (255, 160, 0))
    mi.draw_dashed(d, tuple(A), S["thA"], 90, (255, 255, 0)); mi.draw_dashed(d, tuple(B), S["thB"], 90, (255, 255, 0))
    mi.draw_arrow(d, tuple(A), c["th"], 80, (255, 0, 0))
    for p_, lab, col in ((C, "C", (255, 255, 255)), (A, "A", (0, 255, 0)), (B, "B", (255, 160, 0))):
        rr = r + 4; d.ellipse([p_[0] - rr, p_[1] - rr, p_[0] + rr, p_[1] + rr], outline=col, width=3)
        d.text((p_[0] + rr + 2, p_[1] - rr - 4), lab, fill=col, font=FB, stroke_width=2, stroke_fill="black")
    kind = {"chain": "chain (C hits A, A hits B)", "carom": "carom (C hits A, then C hits B)", "bank": "bank (C hits A, A bounces off cushion, hits B)"}[S["kind"]]
    tag = "best effort (no direct push reaches B)" if meta["fallback"] else ("user goal" if c["errA"] <= 15 and c["errB"] <= 15 else "alternative goal")
    rng = "all directions" if meta["fallback"] else f"{len(cs)} directions (physical A dirs +-30 deg)"
    bdir = "misses B" if c["thB"] is None else f"{c['thB']:.0f} deg"
    txt = [f"{sc}: {kind}",
           f"user: thetaA {S['thA']:.0f}  thetaB {S['thB']:.0f}  (yellow dashed)   |   goal force on A: {c['th']:.0f} deg (red), candidates: {rng}",
           f"planned B dir: {bdir} (orange)   errA {c['errA']:.0f}  errB {c['errB']:.0f}   "
           f"P(order) {c['p_phys']}   {tag}   prompt {c['prompt']} (round 1, before learning)"] + lines_txt
    txt = [w for t_ in txt[:3] for w in textwrap.wrap(t_, 98)] + txt[3:]
    for i, ln in enumerate(txt):
        d.text((8, H + 8 + i * 24), ln, fill="black", font=F)
    path = os.path.join(OUT, f"{sc}_input.jpg"); pv.save(path, quality=90); return path


def main():
    paths = [one(sc) for sc in seg.ORDER]
    ims = [Image.open(p) for p in paths]; w = max(i.size[0] for i in ims); h = max(i.size[1] for i in ims)
    sheet = Image.new("RGB", (w * 2, h * 4), "white")
    for k, im in enumerate(ims): sheet.paste(im, ((k % 2) * w, (k // 2) * h))
    sheet.save(os.path.join(OUT, "all_input.jpg"), quality=85); print("\n".join(paths))


if __name__ == "__main__":
    main()
