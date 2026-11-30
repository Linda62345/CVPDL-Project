"""
dual_new_prompt（2026-11-30 使用者修改）：pool1–4 都改成「母球先撞 A，母球自己再去撞 B」（開侖），
caption 寫出這條路徑；兩個目標力同時給（和 dual 一樣用 --merge_rows）。

- pool1：黃球(C)撞紅球(A)，黃球再去撞白球(B)。原本是紅球去撞白球的接力。
- pool2：白→紅，白再→綠（原本就是開侖，只改 caption）。
- pool3：白→黃，白球彈顆星到角落附近，再撞紅球。
- pool4：白→藍，白再→黃（原本的開侖版）。
- pool5–8（2026-11-30 補齊成 8 張）：使用者沒有改，沿用原本的接力設計（母球→A，A 再→B），
  caption 用同樣「寫出路徑」的寫法；箭頭方向和 dual/ 相同。
箭頭方向：用 baseline/make_inputs.solve(sc, "carom")，在照片平面上算（斜角照片只是近似）。
不改 dual/ 和 baseline/ 的任何檔案。
用法：goal-force/venv/bin/python twoGoal/experiments/03_dual_new_prompt/make_dualnew_inputs.py
"""
import csv, json, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)                   # twoGoal/experiments/
REPO = os.path.dirname(os.path.dirname(EXP))  # CVPDL-Project/
sys.path.insert(0, os.path.join(EXP, "01_baseline"))
sys.path.insert(0, os.path.join(EXP, "02_dual"))
sys.path.insert(0, os.path.join(REPO, "goal-force"))
import make_inputs as mi          # noqa: E402  baseline 的場景、幾何
from make_dual_inputs import build_control  # noqa: E402

DATA = os.path.join(HERE, "data"); IMGS = os.path.join(DATA, "images"); PREV = os.path.join(HERE, "previews")
TAIL = " The camera is static."
PROMPTS = {
    "pool1": "A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, "
             "and then the yellow ball keeps rolling and hits the white ball.",
    "pool2": "A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of it first, "
             "and then the cue ball glances off and hits the green ball.",
    "pool3": "A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, "
             "then bounces off the cushion near the corner, and then hits the red ball.",
    "pool4": "A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, "
             "and then the cue ball glances off and hits the yellow ball.",
    "pool5": "A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, "
             "and then the brown ball rolls on and hits the teal ball.",
    "pool6b": "Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, "
              "and then the green ball rolls on and hits the black ball. The cue stick lying on the table stays still.",
    "pool7": "A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, "
             "and then the yellow ball rolls on and hits the red ball.",
    "pool8": "A cue stick strikes the white cue ball once. The cue ball hits the red ball first, "
             "and then the red ball rolls on and hits the yellow ball.",
}
CAROM = {"pool1", "pool2", "pool3", "pool4"}   # 母球撞 A 後自己去撞 B；其他是接力（A 去撞 B）


def main():
    os.makedirs(IMGS, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    summ = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
    pct = (mi.FORCE - mi.MIN_F) / (mi.MAX_F - mi.MIN_F)
    travel = mi.W / 8 + (mi.W / 2 - mi.W / 8) * pct
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
        fontb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    except OSError:
        font = fontb = ImageFont.load_default()
    info = []
    for name, prompt in PROMPTS.items():
        sc = next(s for s in mi.SCENES if s["name"] == name)
        s = summ[f"{name}_arrowA_goal"]
        kind = "carom" if name in CAROM else "chain"
        if kind == "carom":
            a_ang, b_ang, err, cut, extra = mi.solve(sc, "carom")
        else:  # 和 dual/ 一樣：baseline 的 arrowA 版（箭頭=A、文字=B）
            a_ang, b_ang, err, cut, extra = s["arrow_angle"], s["text_angle"], s["err"], s["cut"], None
        C, A, B = s["C"], s["A"], s["B"]
        img = f"{name}.png"
        shutil.copy(os.path.join(EXP, "01_baseline", "data", "images", img), os.path.join(IMGS, img))
        cap = prompt + TAIL
        rows = [dict(image=img, projectile_force_angle=-1.0, projectile_force_magnitude=-1.0,
                     projectile_coordx=C[0], projectile_coordy=mi.H - C[1], projectile_mass=-1,
                     target_indirect_force_angle=round(t, 1), target_indirect_force_magnitude=mi.FORCE,
                     target_coordx=P[0], target_coordy=mi.H - P[1], target_mass=-1,
                     width=mi.W, height=mi.H, caption=cap) for P, t in [(A, a_ang), (B, b_ang)]]
        path = os.path.join(DATA, f"{name}_dualnew.csv")
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        # ---- 預覽（左：照片+箭頭+規劃路徑細線；右：真的合併控制訊號）
        _, merged = build_control(path)
        crop = Image.open(os.path.join(IMGS, img)).convert("RGB")
        box = s["crop_box"]; k = mi.W / (box[2] - box[0])
        T = lambda p: ((p[0] - box[0]) * k, (p[1] - box[1]) * k)
        pv = Image.new("RGB", (mi.W * 2, mi.H + 110), "white"); pv.paste(crop, (0, 0)); d = ImageDraw.Draw(pv)
        if extra:
            P_, hit = extra
            d.line([tuple(C), T(P_)] + ([T(hit)] if hit else []) + [tuple(B)], fill=(255, 255, 255), width=2)
        else:
            d.line([tuple(C), tuple(A), tuple(B)], fill=(255, 255, 255), width=2)
        for p, lab, col in [(C, "C " + sc["names"][0], (255, 255, 255)), (A, "A " + sc["names"][1], (0, 255, 0)),
                            (B, "B " + sc["names"][2], (255, 160, 0))]:
            d.ellipse([p[0] - 16, p[1] - 16, p[0] + 16, p[1] + 16], outline=col, width=3)
            d.text((p[0] + 19, p[1] - 16), lab, fill=col, font=fontb, stroke_width=2, stroke_fill="black")
        eA = mi.draw_arrow(d, tuple(A), a_ang, travel, (0, 255, 0))
        eB = mi.draw_arrow(d, tuple(B), b_ang, travel, (255, 160, 0))
        ch1 = merged[..., 1].numpy()
        bg = np.asarray(crop).astype(np.float32) * 0.35
        right = np.clip(bg + np.stack([ch1.max(0) * 255, ch1.max(0) * 120, ch1[0] * 255], -1), 0, 255).astype(np.uint8)
        pv.paste(Image.fromarray(right), (mi.W, 0))
        inA = 10 <= eA[0] <= mi.W - 10 and 10 <= eA[1] <= mi.H - 10
        inB = 10 <= eB[0] <= mi.W - 10 and 10 <= eB[1] <= mi.H - 10
        flag = "OK" if err <= 10 else f"NOT feasible in image plane (err {err:.0f}°)"
        kl = "carom: C hits A, then C hits B" if kind == "carom" else "chain: C hits A, then A hits B"
        lines = [f"{name} [{kl}]  A {sc['names'][1]} {a_ang:.0f}° ({mi.dir_word(a_ang)}) in-frame={inA}  |  "
                 f"B {sc['names'][2]} {b_ang:.0f}° ({mi.dir_word(b_ang)}) in-frame={inB}",
                 f"plan check: {flag}, cut {cut:.0f}°.  white thin line = planned cue-ball path (image-plane approx.)",
                 "caption: " + cap]
        for i, ln in enumerate(lines):
            d.text((8, mi.H + 6 + i * 26), ln, fill="black", font=font)
        pv.save(os.path.join(PREV, f"{name}_dualnew.jpg"), quality=90)
        info.append(dict(scene=name, kind=kind, A_angle=round(a_ang, 1), B_angle=round(b_ang, 1), err=round(err, 1),
                         cut=round(cut, 1), A_in_frame=inA, B_in_frame=inB, caption=cap))
        print(info[-1])
    json.dump(info, open(os.path.join(HERE, "scenes_summary.json"), "w"), ensure_ascii=False, indent=1)
    ims = [Image.open(os.path.join(PREV, f"{n}_dualnew.jpg")) for n in PROMPTS]
    w, h = ims[0].size
    rows_ = (len(ims) + 1) // 2
    sheet = Image.new("RGB", (w * 2, h * rows_), "white")
    for i, im_ in enumerate(ims):
        sheet.paste(im_, ((i % 2) * w, (i // 2) * h))
    sheet.resize((w, h * rows_ // 2)).save(os.path.join(PREV, "all_dualnew.jpg"), quality=88)


if __name__ == "__main__":
    main()
