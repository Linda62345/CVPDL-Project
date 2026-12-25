# chainvid.py <scene> <out_h264.mp4> "<name>|<gray/green/red>|tag2,tag3,tag4,tag5" ...   (run from dominoRepair/)
# 每欄：第 1 回合（共用）+ 各回合影片接起來；左上標回合，欄頂色條標做法。
import sys, glob, cv2, numpy as np, subprocess, os
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 26, index=0)
COL = {'gray': (90, 90, 90), 'green': (30, 130, 60), 'red': (170, 40, 40)}
FF = '/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/goal-force/venv/lib/python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2'
def rd(p):
    c = cv2.VideoCapture(p); fr = []
    while True:
        ok, f = c.read()
        if not ok: break
        fr.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    return fr
def txt(img, s, bg=(0, 0, 0)):
    im = Image.fromarray(img); d = ImageDraw.Draw(im); w = d.textlength(s, font=F) + 16
    d.rectangle([0, 0, w, 38], fill=bg); d.text((8, 2), s, font=F, fill=(255, 255, 255)); return np.asarray(im)
def bar(w, s, c):
    im = Image.new('RGB', (w, 46), c); ImageDraw.Draw(im).text((12, 6), s, font=F, fill=(255, 255, 255)); return np.asarray(im)
n, out = sys.argv[1:3]; W, H = 640, 368
t1 = rd(glob.glob(f'experiments/10_baseline/gf_outputs/*__{n}__*seed_0.mp4')[0])
cols = []
for spec in sys.argv[3:]:
    name, c, tags = spec.split('|'); seq = [(f, '第 1 回合') for f in t1]
    for k, t in enumerate(tags.split(',')):
        tg, sd = (t.split(':') + ['0'])[:2]
        g = glob.glob(f'experiments/11_two_turn/gf_outputs/*_{n}_{tg}__*seed_{sd}.mp4')
        g = [x for x in g if not x.endswith(('control-signal.mp4', 'with-prompt.mp4'))]
        v = rd(g[0]); seq += [(v[0], f'第 {k + 2} 回合起始圖')] * 8 + [(f, f'第 {k + 2} 回合') for f in v]
    seq += [seq[-1]] * 16; cols.append((name, COL[c], seq))
T = min(len(s) for _, _, s in cols)
vw = cv2.VideoWriter(out + '.tmp.mp4', cv2.VideoWriter_fourcc(*'mp4v'), 12, (W * len(cols), H + 46))
for t in range(T):
    fr = np.hstack([np.vstack([bar(W, nm, c), txt(cv2.resize(s[t][0], (W, H)), s[t][1])]) for nm, c, s in cols])
    vw.write(cv2.cvtColor(fr, cv2.COLOR_RGB2BGR))
vw.release()
subprocess.run([FF, '-y', '-loglevel', 'error', '-i', out + '.tmp.mp4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-movflags', '+faststart', out], check=True)
os.remove(out + '.tmp.mp4'); print(out, T)
