"""簡報用失敗例子：實驗 17 的 pool7，3 次嘗試並排（只用 CPU）。

pool7 的 3 支都在生成到第 30 步時被自動驗證器提早停掉（A 提早動），所以只有第 30 步的預覽影片
（81 幀、畫質比完整影片差一點，但動作已經看得出來）。
前 1.5 秒標出 C、A、B 和 goal force 箭頭；結尾停格 2.5 秒寫失敗原因。
輸出：fail17_pool7.mp4、fail17_pool7_last.jpg、fail17_pool7_frames.jpg（每支取幾幀的對照圖）。
"""
import glob, json, os
import cv2
import imageio.v2 as imageio
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(os.path.dirname(HERE))
W, H, PW, PH, TOP, BOT = 832, 480, 554, 320, 56, 64
S = {s["scene"]: s for s in json.load(open(os.path.join(EXP, "01_baseline/scenes_summary.json")))}["pool7"]
TRIALS = {json.loads(l)["tid"]: json.loads(l) for l in open(os.path.join(EXP, "17_learned_alt_plan/results/bo17_trials.jsonl"))}
PROMPT = {"P1": "P1: + 'A stays still until the cue ball reaches it'",
          "P2": "P2: P1 + 'cue stick pushes the cue ball hard'",
          "P3": "P3: P1 + 'B stays still until it is hit'",
          "P4": "P4: no waiting sentence"}


def frames(path):
    vc = cv2.VideoCapture(path); out = []
    while True:
        ok, f = vc.read()
        if not ok: break
        out.append(cv2.resize(f, (W, H)))
    return out, vc.get(cv2.CAP_PROP_FPS) or 15.0


def text(img, s, org, scale, col, th=1):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, th, cv2.LINE_AA)


def mark(img, ang, alpha):
    ov = img.copy()
    for k, col in (("C", (255, 255, 255)), ("A", (0, 220, 255)), ("B", (80, 80, 255))):
        x, y = S[k]; cv2.circle(ov, (x, y), 20, col, 2, cv2.LINE_AA)
        cv2.putText(ov, k, (x + 18, y - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2, cv2.LINE_AA)
    a = np.radians(ang); x, y = S["A"]; q = (int(x + 80 * np.cos(a)), int(y - 80 * np.sin(a)))
    cv2.arrowedLine(ov, (x, y), q, (0, 0, 255), 4, cv2.LINE_AA, tipLength=0.3)
    return cv2.addWeighted(ov, alpha, img, 1 - alpha, 0)


def panel(f, head, sub, foot):
    p = np.full((TOP + PH + BOT, PW, 3), 24, np.uint8); p[TOP:TOP + PH] = cv2.resize(f, (PW, PH))
    cv2.rectangle(p, (0, 0), (PW, TOP), (40, 40, 140), -1)
    text(p, head, (10, 24), 0.62, (255, 255, 255), 2); text(p, sub, (10, 46), 0.42, (235, 235, 235))
    for j, line in enumerate(foot): text(p, line, (10, TOP + PH + 24 + 24 * j), 0.47, (140, 140, 255))
    return p


def main():
    vids = []
    for g in ("g1", "g2", "g3"):
        tid = f"{g}_pool7"; t = TRIALS[tid]
        f = glob.glob(os.path.join(EXP, "17_learned_alt_plan/outputs/pool7", tid, "*preview_step30.mp4"))[0]
        F, fps = frames(f); vids.append((tid, t, F))
    n = min(len(v[2]) for v in vids); out = []
    for i in range(n + int(2.5 * fps)):
        j = min(i, n - 1); done = i >= n - 1; row = []
        for k, (tid, t, F) in enumerate(vids):
            img = F[j].copy()
            if i < 1.5 * fps: img = mark(img, t["th"], 0.9 if i < fps else 0.9 * (1.5 * fps - i) / (0.5 * fps))
            d = t["s30"]["early_A_d"]
            foot = [f"X  A (yellow) starts moving by itself;", f"   cue ball still ~{d:.0f} ball radii away, never moves"] if done else []
            row.append(panel(img, f"Try {k + 1}: goal force on A, {t['th']:.0f} deg", PROMPT[t["prompt"]], foot))
            row.append(np.full((row[-1].shape[0], 6, 3), 255, np.uint8))
        fr = np.hstack(row[:-1]); out.append(fr)
    w = imageio.get_writer(os.path.join(HERE, "fail17_pool7.mp4"), fps=fps, codec="libx264", quality=8, macro_block_size=2,
                           ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    for fr in out: w.append_data(fr[:, :, ::-1])
    w.close()
    cv2.imwrite(os.path.join(HERE, "fail17_pool7_last.jpg"), out[-1])
    # 對照圖：第一支的第 0、12、24、40 幀（C、A、B 標在第 0 幀）
    F = vids[0][2]; idx = [0, 12, 24, 40]
    tiles = []
    for i in idx:
        im = cv2.resize(mark(F[i].copy(), vids[0][1]["th"], 0.9) if i == 0 else F[i].copy(), (416, 240))
        text(im, f"frame {i}", (8, 230), 0.6, (255, 255, 255), 2); tiles.append(im)
    cv2.imwrite(os.path.join(HERE, "fail17_pool7_frames.jpg"), np.hstack(tiles))


if __name__ == "__main__":
    main()
