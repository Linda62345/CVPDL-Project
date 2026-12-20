"""簡報用對比影片：左 = baseline（實驗 01，沒有規劃），右 = 實驗 17（規劃 + 邊跑邊學）。

baseline 怎麼挑（固定規則，不挑最差的）：實驗 01 裡「箭頭放在 A、caption 寫碰撞順序（order）」那一支，
和實驗 17 一樣是一支 goal force 箭頭放在 A。實驗 01 這三個場景各 4 支，全部失敗（0/4）。
兩邊前 1.5 秒畫出 goal force 箭頭（位置、方向照實際輸入）。最後的停格放結果說明。
輸出：compare17_<scene>.mp4（1664×600，H.264）和 compare17_all.mp4（三個接在一起）。
"""
import glob, os
import cv2
import imageio.v2 as imageio
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(os.path.dirname(HERE))
W, H, TOP, BOT = 832, 480, 64, 56

CASES = [
    dict(scene="pool1", tid="g1_pool1",
         base_txt="X  Red moves the wrong way; white is never hit",
         ours_txt="OK  Yellow hits red, then glances off and hits white  (first success on this scene)"),
    dict(scene="pool2", tid="g2_pool2",
         base_txt="X  White and red stick together and drift; green is never hit",
         ours_txt="OK  White hits red first, then glances off and hits green"),
    dict(scene="pool8", tid="g1_pool8",
         base_txt="X  Red moves the wrong way; texture appears on the white ball",
         ours_txt="OK  White hits red, red rolls on and hits yellow"),
]


def parse(path):
    b = os.path.basename(path)
    x, y = [float(v) for v in b.split("tgt_coords_")[1].split("__")[0].split("_")]
    ang = float(b.split("tgt_indirect_angle_")[1].split("__")[0]); f = float(b.split("tgt_indirect_force_")[1].split("__")[0])
    return (x * W, (1 - y) * H), ang, f


def frames(path):
    vc = cv2.VideoCapture(path); out = []
    while True:
        ok, f = vc.read()
        if not ok: break
        out.append(cv2.resize(f, (W, H)))
    return out, vc.get(cv2.CAP_PROP_FPS) or 15.0


def arrow(img, p, ang, alpha):
    ov = img.copy(); a = np.radians(ang); L = 90
    q = (int(p[0] + L * np.cos(a)), int(p[1] - L * np.sin(a)))
    cv2.circle(ov, (int(p[0]), int(p[1])), 26, (0, 0, 255), 3, cv2.LINE_AA)
    cv2.arrowedLine(ov, (int(p[0]), int(p[1])), q, (0, 0, 255), 5, cv2.LINE_AA, tipLength=0.3)
    return cv2.addWeighted(ov, alpha, img, 1 - alpha, 0)


def text(img, s, org, scale, col, th=1):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, th, cv2.LINE_AA)


def panel(f, head, sub, foot, foot_col, head_col):
    p = np.full((TOP + H + BOT, W, 3), 24, np.uint8); p[TOP:TOP + H] = f
    cv2.rectangle(p, (0, 0), (W, TOP), head_col, -1)
    text(p, head, (14, 28), 0.8, (255, 255, 255), 2); text(p, sub, (14, 54), 0.52, (235, 235, 235))
    if foot: text(p, foot, (14, TOP + H + 36), 0.58, foot_col, 1)
    return p


def build(c):
    base = [f for f in glob.glob(os.path.join(EXP, "01_baseline/outputs/order", f"*{c['scene']}__*seed_0.mp4"))
            if "prompt" not in f and "control" not in f]
    ours = [f for f in glob.glob(os.path.join(EXP, "17_learned_alt_plan/outputs", c["scene"], c["tid"], "*.mp4"))
            if f.split("seed_")[1].split(".")[0].isdigit()]
    # baseline：箭頭在 A（A 的座標和實驗 17 的 target 一樣）
    pa17, ang17, f17 = parse(ours[0])
    base = min(base, key=lambda f: np.hypot(*(np.array(parse(f)[0]) - pa17)))
    pa0, ang0, f0 = parse(base)
    F0, fps = frames(base); F1, _ = frames(ours[0]); n = min(len(F0), len(F1))
    out = []
    for i in range(n + int(2.5 * fps)):                                  # 最後停格 2.5 秒
        j = min(i, n - 1); done = i >= n - 1
        a, b = F0[j].copy(), F1[j].copy()
        if i < 1.5 * fps:
            al = 0.9 if i < fps else 0.9 * (1.5 * fps - i) / (0.5 * fps)
            a = arrow(a, pa0, ang0, al); b = arrow(b, pa17, ang17, al)
        L = panel(a, "Baseline: no planning", f"Exp 01: one goal force on A ({ang0:.0f} deg, force {f0:.0f}), order caption",
                  c["base_txt"] if done else "", (120, 120, 255), (70, 70, 70))
        R = panel(b, "Ours (Exp 17): planned + learned online", f"one goal force on A, planned angle ({ang17:.0f} deg, force {f17:.0f}) + planned prompt",
                  c["ours_txt"] if done else "", (120, 255, 120), (60, 120, 40))
        fr = np.hstack([L, np.full((L.shape[0], 8, 3), 255, np.uint8), R])
        out.append(fr)
    print(c["scene"], "baseline:", os.path.basename(base)[:90], "| ours:", os.path.basename(ours[0])[:60])
    return out, fps


def write(path, frs, fps):
    w = imageio.get_writer(path, fps=fps, codec="libx264", quality=8, macro_block_size=8,
                           ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    for f in frs: w.append_data(f[:, :, ::-1])
    w.close()


if __name__ == "__main__":
    allf = []
    for c in CASES:
        frs, fps = build(c)
        write(os.path.join(HERE, f"compare17_{c['scene']}.mp4"), frs, fps)
        cv2.imwrite(os.path.join(HERE, f"compare17_{c['scene']}_last.jpg"), frs[-1])
        allf += frs
    write(os.path.join(HERE, "compare17_all.mp4"), allf, fps)
