"""
把「成功的影片」和同一個場景之前失敗的嘗試剪成一支影片，看每個場景怎麼從失敗變成成功。
- 場景：使用者確認過有成功的 pool8、pool7、pool4、pool2、pool5（SUCCESS_VIDEOS.md；pool5 是 12/07 加的）。
- 每個場景依實驗順序（01 → 02 → 03 → 05 → 07 → 09 → 10 → 11）放影片，放到「最後一支成功」為止。
- 12/05 更新：加入 11（caption 對照、GF-WM main、配對）和第四輪的使用者判斷（S14、S15）。
- 同一個條件有多個 seed 時：整組都失敗只放 seed 0（標註其他 seed 也失敗）；有成功就全部放。
- 成功 / 失敗：使用者看過的用使用者的判斷，其他用驗證器的順序成功（08_verify_loop/results/rescore_all.json）。
- 每段上方有標籤（英文，因為專案裡沒有中文字型）：場景、實驗、條件、給模型的力、結果。
- 用 -with-prompt 版本（前 16 幀畫了力的箭頭：紅 = 直接力、綠 = A 的目標力、橘 = B 的目標力）。
輸出：success_progression_<場景>.mp4（一個場景一支）、success_progression.mp4（全部接在一起）、clips.json（片段清單）
用法：goal-force/venv/bin/python twoGoal/experiments/compilation/make_compilation.py
"""
import json, os, re
import cv2, imageio, numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
rows = json.load(open(os.path.join(EXP, "08_verify_loop", "results", "rescore_all.json")))
W, H, BAR, FPS = 832, 480, 78, 15
F_BIG, F_MID, F_SMALL = (ImageFont.load_default(size=s) for s in (30, 20, 17))
EXP_NAME = {"01": "Exp 01 baseline (one goal dot)", "02": "Exp 02 two goal dots", "03": "Exp 03 two goal dots + path caption",
            "05": "Exp 05 plan -> video (v1)", "07": "Exp 07 planner v2", "09": "Exp 09 alternative goal", "10": "Exp 10 learned planner", "11": "Exp 11 GF world model planner"}
COND = {"arrowA_goal": "goal dot on A, caption: directions", "arrowA_order": "goal dot on A, caption: order",
        "arrowB_goal": "goal dot on B, caption: directions", "arrowB_order": "goal dot on B, caption: order",
        "dual_goal": "goal dots on A and B, caption: directions", "dual_order": "goal dots on A and B, caption: order",
        "dualnew": "goal dots on A and B, caption: full path", "B1": "B1: goal dot on A (planned direction)",
        "B2": "B2: DIRECT push on cue ball (planned)", "B1v2": "B1v2: goal dot on A (planned)", "B1delay": "B1delay: goal dot on A, starts late",
        "B2v2": "B2v2: DIRECT push on cue ball (planned)", "B2naive": "B2naive: DIRECT push, aim at A's center",
        "B2alt": "B2alt: DIRECT push for alternative goal", "B2orig": "B2orig: DIRECT push (best effort)", "L": "L: DIRECT push from learned planner",
        "capgeneric": "same push as Exp 10 success, caption WITHOUT directions", "main": "main: DIRECT push from GF world model, your arrows",
        "pair": "PAIR: same as main but B arrow changed (only caption changes)"}
SCENES = [("pool8", "C white -> A red -> B yellow (chain), goal: A 215 deg, B 215 deg"),
          ("pool7", "C white -> A yellow -> B red (chain), goal: A 160 deg, B 160 deg"),
          ("pool4", "C white -> A blue, then C -> B yellow (carom), goal: A 352 deg, B 82 deg"),
          ("pool2", "C white -> A red, then C -> B green (carom), goal: A 29 deg, B 119 deg"),
          ("pool5", "C white -> A brown -> B teal (chain), goal: A 31 deg, B 28 deg")]
ORDER = ["01", "02", "03", "05", "07", "09", "10", "11"]
CORDER = ["arrowA_goal", "arrowA_order", "arrowB_goal", "arrowB_order", "dual_goal", "dual_order", "dualnew", "B1", "B2",
          "B1v2", "B1delay", "B2v2", "B2naive", "B2alt", "B2orig", "L", "capgeneric", "main", "pair"]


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
    a = np.asarray(im)
    return [a] * frames


def clip(r, note=""):
    f = os.path.join(EXP, r["file"]); wp = f[:-4] + "-with-prompt.mp4"
    cap = cv2.VideoCapture(wp if os.path.exists(wp) else f); out = []
    ok_user, ok = r["user"] != "", r["final"]
    badge, col = (("SUCCESS (you confirmed)", (60, 200, 90)) if ok_user else ("SUCCESS (auto, not yet checked)", (230, 190, 40))) if ok else ("FAIL", (220, 70, 70))
    bar = Image.new("RGB", (W, BAR), (20, 20, 28)); d = ImageDraw.Draw(bar)
    d.text((10, 6), f"{r['scene']} | {EXP_NAME[r['exp']]} | seed {r['seed']}{note}", font=F_MID, fill=(240, 240, 240))
    d.text((10, 32), COND.get(r["cond"], r["cond"]), font=F_SMALL, fill=(200, 200, 210))
    d.text((10, 54), force_text(r["file"]), font=F_SMALL, fill=(170, 170, 185))
    bw = d.textlength(badge, font=F_MID) + 20
    d.rectangle([W - bw - 10, 30, W - 10, 62], fill=col); d.text((W - bw, 34), badge, font=F_MID, fill=(15, 15, 15))
    bar = np.asarray(bar)
    while True:
        okf, im = cap.read()
        if not okf:
            break
        out.append(np.vstack([bar, cv2.cvtColor(cv2.resize(im, (W, H)), cv2.COLOR_BGR2RGB)]))
    out += [out[-1]] * 8   # 最後一幀停一下
    return out


frames, listing = [], []
intro = card(["How each scene went from failure to success",
                "Green = success you confirmed, yellow = auto-judged success (not yet checked), red = fail",
                "Success = cue hits A first, then B is hit (your definition; directions not required)",
                "Arrows in the first frames: red = direct push on cue ball, green/orange = goal dots on A / B"],
               [F_BIG, F_SMALL, F_SMALL, F_SMALL], 45)
frames += intro
for sc, desc in SCENES:
    start = len(frames)
    rs = [r for r in rows if r["scene"] == sc and r["exp"] in ORDER and "pool4chain" not in r["cond"]]
    rs.sort(key=lambda r: (ORDER.index(r["exp"]), CORDER.index(r["cond"]), r["seed"]))
    last = max(i for i, r in enumerate(rs) if r["final"])
    rs = rs[:last + 1]
    groups = {}
    for r in rs:
        groups.setdefault((r["exp"], r["cond"]), []).append(r)
    sel = []
    for (e, c), g in groups.items():
        if any(r["final"] for r in g) or len(g) == 1:
            sel += [(r, "") for r in g]
        else:
            sel.append((g[0], f" (seeds {', '.join(str(r['seed']) for r in g[1:])} also fail)"))
    n_ok = sum(r["final"] for r, _ in sel)
    frames += card([sc, desc, f"{len(sel)} clips, {n_ok} successful"], [F_BIG, F_MID, F_MID], 30)
    for r, note in sel:
        frames += clip(r, note)
        listing.append(dict(scene=sc, exp=r["exp"], cond=r["cond"], seed=r["seed"], success=r["final"], judged_by="user" if r["user"] else "auto", file=r["file"]))
    one = os.path.join(HERE, f"success_progression_{sc}.mp4")
    imageio.mimwrite(one, intro + frames[start:], fps=FPS, quality=7, macro_block_size=2)
    print(sc, len(sel), "clips", round((len(frames) - start) / FPS, 1), "sec ->", one, flush=True)
out = os.path.join(HERE, "success_progression.mp4")
imageio.mimwrite(out, frames, fps=FPS, quality=7, macro_block_size=2)
json.dump(listing, open(os.path.join(HERE, "clips.json"), "w"), indent=1)
print(out, len(frames) / FPS, "sec")
