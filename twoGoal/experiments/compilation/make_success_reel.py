"""
成功影片合輯（2026-12-05）：只放使用者親自確認成功的影片（SUCCESS_VIDEOS.md 的 S1–S20，不含撤回的 S8）。
- 順序照 S 編號（= 實驗的時間順序），方便和 SUCCESS_VIDEOS.md 對照。
- 每段上方有標籤（英文，專案裡沒有中文字型）：S 編號、場景、實驗、給模型的力、caption 類型、方向誤差。
- 用 -with-prompt 版本（前幾幀畫了力的箭頭：紅 = 直接力、綠 = A 的目標力、橘 = B 的目標力）。
- 只用 CPU（OpenCV 讀影片、imageio 寫檔），不會用到 GPU。
輸出：success_reel.mp4（全部）、success_reel_<場景>.mp4（一個場景一支）、success_reel.json（片段清單）
用法：goal-force/venv/bin/python twoGoal/experiments/compilation/make_success_reel.py
"""
import json, os, re
import cv2, imageio, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
W, H, BAR, FPS = 832, 480, 78, 15
F_BIG, F_MID, F_SMALL = (ImageFont.load_default(size=s) for s in (30, 20, 17))
GREEN = (60, 200, 90)

# S 編號 → 標籤。檔案路徑從 SUCCESS_VIDEOS.md 讀，避免兩邊不一致。
INFO = {
    "S1": ("Exp 02 two goal dots", "goal dots on A and B, caption: order only", "A err 118 (A barely moved), B err 1"),
    "S2": ("Exp 03 two goal dots + path caption", "goal dots on A and B, caption: full path", "A did not move, B err 14"),
    "S3": ("Exp 05 plan -> video", "goal dot on A (planned), caption: simulated result", "A err 20, B err 13"),
    "S4": ("Exp 05 plan -> video", "DIRECT push on cue ball (planned)", "A err 2, B err 7 (most accurate)"),
    "S5": ("Exp 07 planner v2", "goal dot on A (planned)", "A err 140, B err 44"),
    "S6": ("Exp 07 planner v2", "DIRECT push on cue ball (planned)", "A err 30, B err 6"),
    "S7": ("Exp 07 planner v2", "DIRECT push (plan used 2 cushions; video skipped them)", "A err 12, B err 52"),
    "S9": ("Exp 07 aim at A's center", "DIRECT push, aim at A's center", "A err 10, B err 12"),
    "S10": ("Exp 10 learned planner", "DIRECT push from learned planner", "A err 10, B err 5"),
    "S11": ("Exp 10 learned planner", "DIRECT push from learned planner (cue ball turns orange)", "A err 3, B: hallucinated ball"),
    "S12": ("Exp 10 learned planner", "DIRECT push from learned planner", "A err 13, B err 51"),
    "S13": ("Exp 10 learned planner", "DIRECT push from learned planner", "A err 11, B err 12"),
    "S14": ("Exp 11 GF world model, PAIR", "B arrow changed to 45 deg; caption says B -> upper right", "B went ~108 deg (old goal), not 45"),
    "S15": ("Exp 11 GF world model, PAIR", "B arrow changed to 90 deg; caption says B -> top", "B went ~178 deg, not 90"),
    "S16": ("Exp 05 plan -> video", "DIRECT push on cue ball (planned, same angle as S7)", "A err 13, B err 52"),
    "S17": ("Exp 09 original goal", "DIRECT push, best-effort angle for your goal", "A err 1, B err 23"),
    "S18": ("Exp 09 original goal", "DIRECT push, same input as S17 (seed 2, a bit blurry)", "A err 151, B err 18"),
    "S19": ("Exp 09 alternative goal", "DIRECT push for the nearest feasible goal", "carom instead of chain"),
    "S20": ("Exp 11 GF world model", "DIRECT push from GF-WM, caption = your directions", "A barely moved, B err 19"),
}
SCENE_DESC = {"pool8": "white -> red -> yellow (chain)", "pool7": "white -> yellow -> red (chain)",
              "pool4": "white -> blue, white -> yellow (carom)", "pool2": "white -> red, white -> green (carom)",
              "pool5": "white -> brown -> teal (chain)"}


def read_list():
    md = open(os.path.join(EXP, "SUCCESS_VIDEOS.md")).read()
    out = []
    for m in re.finditer(r"^### (S\d+)　(.*?)$\n- 檔案：`([^`]+)`", md, re.M):
        sid, title, f = m.groups()
        if "撤回" in title or sid not in INFO:
            continue
        sc = re.search(r"step-3000_(pool\w+?)__", f).group(1)
        out.append(dict(id=sid, scene=sc, file=f))
    return out


def force_text(f):
    num = lambda p: (float(m.group(1)) if (m := re.search(p, f)) else -1)
    pf, pa, tf, ta = num(r"prj_force_(-?[\d.]+)"), num(r"prj_angle_(-?[\d.]+)"), num(r"tgt_indirect_force_(-?[\d.]+)"), num(r"tgt_indirect_angle_(-?[\d.]+)")
    if pf > 0:
        return f"input: push cue ball {pa:g} deg, force {pf:g}"
    s = f"input: goal dot {ta:g} deg, force {tf:g}"
    if (g := re.search(r"goal2_[\d.]+_[\d.]+_([\d.]+)_([\d.]+)", f)):
        s += f"  +  2nd dot {float(g.group(2)):g} deg"
    return s


def card(lines, sizes, frames):
    im = Image.new("RGB", (W, H + BAR), (20, 20, 28)); d = ImageDraw.Draw(im); y = 150
    for t, f in zip(lines, sizes):
        d.text((40, y), t, font=f, fill=(235, 235, 235)); y += f.size + 18
    return [np.asarray(im)] * frames


def clip(it):
    f = os.path.join(EXP, it["file"]); wp = f[:-4] + "-with-prompt.mp4"
    cap = cv2.VideoCapture(wp if os.path.exists(wp) else f)
    ex, cond, err = INFO[it["id"]]
    bar = Image.new("RGB", (W, BAR), (20, 20, 28)); d = ImageDraw.Draw(bar)
    d.text((10, 6), f"{it['id']} | {it['scene']} | {ex} | seed {re.search(r'seed_(\d+)', f).group(1)}", font=F_MID, fill=(240, 240, 240))
    d.text((10, 32), cond, font=F_SMALL, fill=(200, 200, 210))
    d.text((10, 54), f"{force_text(it['file'])}   |   {err}", font=F_SMALL, fill=(170, 170, 185))
    badge = "SUCCESS"; bw = d.textlength(badge, font=F_MID) + 20
    d.rectangle([W - bw - 10, 4, W - 10, 30], fill=GREEN); d.text((W - bw, 6), badge, font=F_MID, fill=(15, 15, 15))
    bar = np.asarray(bar); out = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        out.append(np.vstack([bar, cv2.cvtColor(cv2.resize(im, (W, H)), cv2.COLOR_BGR2RGB)]))
    return out + [out[-1]] * 8   # 最後一幀停一下


items = read_list()
assert len(items) == 19, [i["id"] for i in items]
intro = card(["Dual-goal billiards: all confirmed successes (19 videos)",
              "Success = cue hits A first, then B is hit (directions not required)",
              "Every clip here was checked by eye and judged a success",
              "Arrows in the first frames: red = direct push on cue ball, green/orange = goal dots on A / B",
              "err = angle between the ball's direction and the goal (deg)"],
             [F_BIG, F_SMALL, F_SMALL, F_SMALL, F_SMALL], 45)
frames, per_scene = list(intro), {}
for it in items:
    c = card([it["id"], f"{it['scene']}: {SCENE_DESC[it['scene']]}"], [F_BIG, F_MID], 12) + clip(it)
    frames += c
    per_scene.setdefault(it["scene"], []).extend(c)
    print(it["id"], it["scene"], round(len(c) / FPS, 1), "sec", flush=True)
for sc, fr in per_scene.items():
    imageio.mimwrite(os.path.join(HERE, f"success_reel_{sc}.mp4"), intro + fr, fps=FPS, quality=7, macro_block_size=2)
imageio.mimwrite(os.path.join(HERE, "success_reel.mp4"), frames, fps=FPS, quality=7, macro_block_size=2)
json.dump(items, open(os.path.join(HERE, "success_reel.json"), "w"), indent=1)
print("success_reel.mp4", round(len(frames) / FPS, 1), "sec;", {k: round(len(v) / FPS, 1) for k, v in per_scene.items()})
