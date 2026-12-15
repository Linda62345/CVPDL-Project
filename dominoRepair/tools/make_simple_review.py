"""給人看的簡單對照（中文標籤、顏色分版本）：灰 = Goal Force 原版、綠 = 現在的修復、紅 = 舊版或原本做法。

  python make_simple_review.py [out_dir]      預設 dominoRepair/review/

輸出：簡單對照_*.jpg（關鍵幀）、影片_*.mp4（慢速並排）。只用現有實驗輸出，不需 GPU。
"""
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TOPIC, read_video, write_video  # noqa: E402

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
F = ImageFont.truetype(FONT, 28, index=0)
FS = ImageFont.truetype(FONT, 22, index=0)
GRAY, GREEN, RED, DARK = (90, 90, 90), (30, 130, 60), (170, 40, 40), (40, 40, 40)
E = os.path.join(TOPIC, "experiments")
OFF = os.path.join(E, "01_official_repair")
V2 = os.path.join(E, "05_fix_v2")
RS = os.path.join(E, "06_resample")
T2 = os.path.join(E, "02_two_turn")


def bar(w, text, color, h=50, sub=None):
    im = Image.new("RGB", (w, h), color)
    d = ImageDraw.Draw(im)
    d.text((12, 7), text, font=F, fill=(255, 255, 255))
    if sub:
        d.text((w - d.textlength(sub, font=FS) - 12, 12), sub, font=FS, fill=(255, 255, 255))
    return np.asarray(im)


def tag(img, txt):
    im = Image.fromarray(np.ascontiguousarray(img))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, d.textlength(txt, font=FS) + 16, 34], fill=(0, 0, 0))
    d.text((8, 2), txt, font=FS, fill=(255, 255, 255))
    return np.asarray(im)


def even(a):
    return a[:a.shape[0] // 2 * 2, :a.shape[1] // 2 * 2]


def view(f, crop, size):
    if crop:
        y0, y1, x0, x1 = crop
        f = f[y0:y1, x0:x1]
    return cv2.resize(f, size, interpolation=cv2.INTER_CUBIC)


def sheet(rows, ts, crop, size, out, title):
    W = size[0] * len(ts)
    parts = [bar(W, title, DARK, 60)]
    for name, color, sub, path, *off in rows:
        v, o = read_video(path)[0], (off[0] if off else 0)  # off：這支影片比原版多幾幀開頭（原版去掉了前 16 幀）
        parts += [bar(W, name, color, sub=sub), np.hstack([tag(view(v[t + o], crop, size), f"第 {t + o} 幀") for t in ts]),
                  np.full((10, W, 3), 255, np.uint8)]
    cv2.imwrite(out, cv2.cvtColor(np.vstack(parts), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])


def video(rows, out, title, size, crop=None, fps=6):
    vids = [read_video(r[3])[0][(r[4] if len(r) > 4 else 0):] for r in rows]
    frames = []
    for t in range(min(len(v) for v in vids)):
        parts = [bar(size[0], title, DARK)]
        for (name, color, sub, *_), v in zip(rows, vids):
            parts += [bar(size[0], name, color, sub=sub), tag(view(v[t], crop, size), f"時間 {t}")]
        frames.append(even(np.vstack(parts)))
    write_video(out, frames, fps, quality=8)


def two_turn(pairs, out, title, fps=10):
    def story(t1, t2):
        a, b = read_video(t1)[0], read_video(t2)[0]
        return ([(f, f"第一回合 第 {i} 幀") for i, f in enumerate(a)] + [(a[-1], "→ 接到第二回合")] * 6
                + [(f, f"第二回合 第 {i} 幀") for i, f in enumerate(b)])
    ss = [story(t1, t2) for *_, t1, t2 in pairs]
    frames = []
    for t in range(min(len(s) for s in ss)):
        parts = [bar(832, title, DARK)]
        for s, (name, color, sub, *_) in zip(ss, pairs):
            f, txt = s[t]
            parts += [bar(832, name, color, sub=sub), tag(cv2.resize(f, (832, 480)), txt)]
        frames.append(even(np.vstack(parts)))
    write_video(out, frames, fps, quality=8)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(TOPIC, "review")
    os.makedirs(out, exist_ok=True)
    p = os.path.join
    RG = os.path.join(E, "07_regen", "domino_push")
    dp = [("① 原版（Goal Force，有問題）", GRAY, "彎道長出大方塊、連鎖停住", p(OFF, "domino_push", "orig.mp4")),
          ("② 現在的修復 seed 0（局部重畫＋第二個目標力＋起點漸進放開＋抽掉停住的幀）", GREEN, "彎道是整齊的扇形；抽 6 幀", p(RG, "regenHe_seed0_retime.mp4")),
          ("③ 現在的修復 seed 1（同一套做法）", GREEN, "後排整排倒到拱門；彎道末端較亂；抽 1 幀", p(RG, "regenHe_seed1_retime.mp4")),
          ("④ 現在的修復 seed 2（同一套做法）", GREEN, "彎道往外倒成尖角；抽 7 幀", p(RG, "regenHe_seed2_retime.mp4")),
          ("⑤ 之前：起點直接重畫、沒抽幀（regenH seed 2）", RED, "第 25 幀在倒的骨牌站回直立，停 8 幀", p(RG, "regenH_seed2.mp4")),
          ("⑥ 更早：只重畫彎道（regenC seed 1）", RED, "沒有方塊，但連鎖卡在彎道", p(RG, "regenC_seed1.mp4"))]
    sheet(dp, [24, 27, 30, 34, 38, 44, 50, 57], (190, 420, 240, 800), (330, 136), p(out, "簡單對照_子題1_單回合修復.jpg"),
          "子題 1：單回合修復（放大骨牌區）")
    video(dp[:4], p(out, "影片_子題1_最新修復_放大.mp4"), "子題1 放大骨牌區（慢速）：原版和 3 個 seed 的修復", (700, 287), (190, 420, 240, 800), fps=6)
    video(dp[:2], p(out, "影片_子題1_最新修復_全畫面.mp4"), "全畫面：上原版 下現在的修復 seed 0", (832, 480), fps=8)
    rs = [("① 原版（Goal Force seed 0，有問題）", GRAY, "鏈尾長出大方塊", p(OFF, "domino_push", "orig.mp4")),
          ("② 對照做法：整支換 seed 重新生成（seed 3）", GREEN, "乾淨，但整支影片都不一樣了", p(RS, "seed3", "orig.mp4"), 16)]
    sheet(rs, [20, 30, 40, 64], (220, 420, 380, 790), (480, 234), p(out, "簡單對照_子題1_換seed重生成.jpg"),
          "子題 1 對照：偵測到壞掉就整支重新生成")
    bp = [("① 原版（Goal Force，本來就沒壞）", GRAY, None, p(OFF, "ball_push", "orig.mp4")),
          ("② 現在的修復（判斷沒有壞 → 完全不動）", GREEN, "和原版一模一樣", p(V2, "ball_push", "v2_transplant_vace.mp4")),
          ("③ 舊版 v1（誤判 5 張壞掉 → 修壞了）", RED, "延後倒、疊成紙片", p(OFF, "ball_push", "pose_hint.mp4"))]
    sheet(bp, [34, 44, 54, 64], (260, 440, 440, 740), (420, 252), p(out, "簡單對照_子題1_ball_push.jpg"),
          "子題 1：ball_push（這支本來就沒壞，修復不應該改它）")
    video(bp, p(out, "影片_子題1_ball_push.mp4"), "ball_push（本來沒壞，不該被改）", (500, 300), (260, 440, 440, 740))
    t2 = [("① 原本做法 M1：直接用最後一幀接", RED, "方塊留著、飛出骨牌", p(T2, "M1.mp4")),
          ("② 現在做法 M3v3：先修好第一回合再接", GREEN, "沒有憑空出現的骨牌", p(T2, "M3v3.mp4"))]
    sheet(t2, [0, 20, 40, 80], (120, 480, 150, 832), (480, 253), p(out, "簡單對照_子題2_兩回合.jpg"),
          "子題 2：第二回合（推後排骨牌往左倒）")
    two_turn([t2[0][:3] + (p(OFF, "domino_push", "orig.mp4"), t2[0][3]),
              t2[1][:3] + (p(V2, "domino_push", "v2_erase.mp4"), t2[1][3])],
             p(out, "影片_子題2_兩回合.mp4"), "子題2：第一回合推倒 A → 第二回合推倒 B")
    print(f"[simple_review] written to {out}")


if __name__ == "__main__":
    main()
