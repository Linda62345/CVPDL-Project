import sys; sys.path.insert(0, 'tools')
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from common import read_video
F = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 30, index=0)
FS = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 22, index=0)

def bar(w, text, color, h=54, sub=None):
    im = Image.new('RGB', (w, h), color); d = ImageDraw.Draw(im)
    d.text((14, 8), text, font=F, fill=(255, 255, 255))
    if sub: d.text((w - d.textlength(sub, font=FS) - 14, 14), sub, font=FS, fill=(255, 255, 255))
    return np.asarray(im)

def tlabel(img, t):
    im = Image.fromarray(img); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 120, 34], fill=(0, 0, 0)); d.text((8, 2), f'第 {t} 幀', font=FS, fill=(255, 255, 255))
    return np.asarray(im)

def sheet(rows, ts, crop, size, out, title):
    W = size[0] * len(ts)
    parts = [bar(W, title, (40, 40, 40), 60)]
    for name, color, sub, path in rows:
        v = read_video(path)[0]
        y0, y1, x0, x1 = crop
        cells = [tlabel(cv2.resize(v[t][y0:y1, x0:x1], size, interpolation=cv2.INTER_CUBIC), t) for t in ts]
        parts += [bar(W, name, color, sub=sub), np.hstack(cells), np.full((10, W, 3), 255, np.uint8)]
    cv2.imwrite(out, cv2.cvtColor(np.vstack(parts), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])

GRAY, GREEN, RED = (90, 90, 90), (30, 130, 60), (170, 40, 40)
E = 'experiments'
sheet([('① 原版（Goal Force 生成的，有問題）', GRAY, '方塊骨牌：倒下後變成正面朝鏡頭的大方塊', f'{E}/01_official_repair/domino_push/orig.mp4'),
       ('② 新版修復 v2（現在的結果）', GREEN, '方塊消失、鏈尾躺平', f'{E}/05_fix_v2/domino_push/v2_transplant_vace.mp4'),
       ('③ 舊版修復 v1（之前的結果，失敗）', RED, '出現 T 字形怪東西', f'{E}/01_official_repair/domino_push/pose_hint.mp4')],
      [30, 36, 44, 64], (240, 420, 580, 790), (420, 360), 'review/簡單對照_子題1_單回合修復.jpg',
      '子題 1：單回合修復（放大彎道末端那張骨牌）')
sheet([('① 原版（Goal Force，本來就沒壞）', GRAY, None, f'{E}/01_official_repair/ball_push/orig.mp4'),
       ('② 新版修復 v2（判斷沒有壞 → 完全不動）', GREEN, '和原版一模一樣', f'{E}/05_fix_v2/ball_push/v2_transplant_vace.mp4'),
       ('③ 舊版修復 v1（誤判 5 張壞掉 → 修壞了）', RED, '骨牌延後倒、疊成紙片', f'{E}/01_official_repair/ball_push/pose_hint.mp4')],
      [34, 44, 54, 64], (260, 440, 440, 740), (420, 252), 'review/簡單對照_子題1_ball_push.jpg',
      '子題 1：ball_push（這支本來就沒壞，修復不應該改它）')
sheet([('① 只用最後一幀接第二回合（M1，原本做法）', RED, '方塊一直留著、右邊飛出一張骨牌', f'{E}/02_two_turn/M1.mp4'),
       ('② 先用新版修好第一回合再接（M3v2，現在的做法）', GREEN, '沒有憑空出現的骨牌', f'{E}/02_two_turn/M3v2.mp4')],
      [0, 20, 40, 80], (120, 480, 150, 832), (480, 253), 'review/簡單對照_子題2_兩回合.jpg',
      '子題 2：第二回合（推後排骨牌往左倒）')
print('ok')
