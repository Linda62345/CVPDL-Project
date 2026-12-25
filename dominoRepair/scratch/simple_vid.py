import sys; sys.path.insert(0, 'tools')
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from common import read_video, write_video
F = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 28, index=0)
FS = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 22, index=0)
def bar(w, text, color, h=50, sub=None):
    im = Image.new('RGB', (w, h), color); d = ImageDraw.Draw(im)
    d.text((12, 7), text, font=F, fill=(255, 255, 255))
    if sub: d.text((w - d.textlength(sub, font=FS) - 12, 12), sub, font=FS, fill=(255, 255, 255))
    return np.asarray(im)
def tl(img, txt):
    im = Image.fromarray(img); d = ImageDraw.Draw(im)
    w = d.textlength(txt, font=FS) + 16
    d.rectangle([0, 0, w, 34], fill=(0, 0, 0)); d.text((8, 2), txt, font=FS, fill=(255, 255, 255)); return np.asarray(im)
def ev(a): return a[:a.shape[0]//2*2, :a.shape[1]//2*2]
GRAY, GREEN, RED = (90, 90, 90), (30, 130, 60), (170, 40, 40)
E = 'experiments'
def video(rows, out, title, size=None, crop=None, fps=6):
    vids = []
    for name, color, sub, path in rows:
        v = read_video(path)[0]; vids.append(v)
    T = min(len(v) for v in vids)
    frames = []
    for t in range(T):
        parts = []
        for (name, color, sub, _), v in zip(rows, vids):
            f = v[t]
            if crop: y0, y1, x0, x1 = crop; f = f[y0:y1, x0:x1]
            if size: f = cv2.resize(f, size, interpolation=cv2.INTER_CUBIC)
            f = tl(np.ascontiguousarray(f), f'第 {t} 幀')
            parts += [bar(f.shape[1], name, color, sub=sub), f]
        W = parts[1].shape[1]
        frames.append(ev(np.vstack([bar(W, title, (40, 40, 40), 50)] + parts)))
    write_video(out, frames, fps, quality=8); print(out, T)
sbs = lambda *a: None
# 子題1 domino_push：放大 + 全畫面
r1 = [('① 原版（有問題）', GRAY, '會變成大方塊', f'{E}/01_official_repair/domino_push/orig.mp4'),
      ('② 新版 v2（現在）', GREEN, '方塊消失', f'{E}/05_fix_v2/domino_push/v2_transplant_vace.mp4'),
      ('③ 舊版 v1（失敗）', RED, 'T 字形怪東西', f'{E}/01_official_repair/domino_push/pose_hint.mp4')]
video(r1, 'review/影片_子題1_單回合修復_放大.mp4', '子題1 放大彎道末端', (420, 360), (240, 420, 580, 790))
video(r1[:2], 'review/影片_子題1_單回合修復_全畫面.mp4', '子題1 全畫面：上原版 下新版', (832, 480))
r2 = [('① 原版（本來就沒壞）', GRAY, None, f'{E}/01_official_repair/ball_push/orig.mp4'),
      ('② 新版 v2（完全不動）', GREEN, '和原版一樣', f'{E}/05_fix_v2/ball_push/v2_transplant_vace.mp4'),
      ('③ 舊版 v1（修壞了）', RED, '延後倒、紙片', f'{E}/01_official_repair/ball_push/pose_hint.mp4')]
video(r2, 'review/影片_子題1_ball_push.mp4', 'ball_push（本來沒壞，不該被改）', (500, 300), (260, 440, 440, 740))
# 子題2：第一回合 + 第二回合接起來
def story(t1, t2):
    a, b = read_video(t1)[0], read_video(t2)[0]
    return [(f, f'第一回合 第 {i} 幀') for i, f in enumerate(a)] + [(a[-1], '→ 接到第二回合')] * 6 + [(f, f'第二回合 第 {i} 幀') for i, f in enumerate(b)]
s1 = story(f'{E}/01_official_repair/domino_push/orig.mp4', f'{E}/02_two_turn/M1.mp4')
s2 = story(f'{E}/05_fix_v2/domino_push/v2_transplant_vace.mp4', f'{E}/02_two_turn/M3v2.mp4')
T = min(len(s1), len(s2)); frames = []
for t in range(T):
    parts = [bar(832, '子題2：第一回合推倒 A → 第二回合推倒 B', (40, 40, 40))]
    for (f, txt), (name, color, sub) in [(s1[t], ('① 原本做法 M1：直接用最後一幀', RED, '方塊留著、飛出骨牌')),
                                         (s2[t], ('② 現在做法 M3v2：先修好再接', GREEN, '沒有多出來的骨牌'))]:
        parts += [bar(832, name, color, sub=sub), tl(np.ascontiguousarray(cv2.resize(f, (832, 480))), txt)]
    frames.append(ev(np.vstack(parts)))
write_video('review/影片_子題2_兩回合.mp4', frames, 10, quality=8); print('t2', T)
