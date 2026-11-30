"""
雙箭頭（零樣本）輸入產生器：同一張圖上同時給 A 和 B 兩個目標力。

- 場景、裁切、角度全部沿用 baseline/make_inputs.py（不改它，只 import）。
- CSV 每個場景兩列：第 1 列 = A 的目標力、第 2 列 = B 的目標力；圖和 caption 相同。
  推論時要用 --merge_rows（inference_goal_force.py 的新選項）把兩列的控制訊號合併成一支影片。
- 預覽圖直接呼叫 Goal Force 的 _generate_control_video 產生真的控制訊號，
  把兩列的通道 1 相加後疊在圖上，確認模型實際會看到什麼。
用法：goal-force/venv/bin/python twoGoal/experiments/02_dual/make_dual_inputs.py
"""
import csv, json, math, os, sys, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)                   # twoGoal/experiments/
REPO = os.path.dirname(os.path.dirname(EXP))  # CVPDL-Project/
sys.path.insert(0, os.path.join(EXP, "01_baseline"))
sys.path.insert(0, os.path.join(REPO, "goal-force"))
import make_inputs as mi  # noqa: E402

DATA = os.path.join(HERE, "data"); IMGS = os.path.join(DATA, "images"); PREV = os.path.join(HERE, "previews")
CAPS = {"goal": mi.caption, "order": None}
# 額外場景：沿用某個 baseline 場景的照片和球位置，但改用使用者指定的打法和角度。
# pool4chain（2026-11-29 使用者指定）：白→藍→黃 接力，藍球往左上去撞黃球。
#   影像平面上藍→黃方向是 107°，切球角約 85°（很薄）；照使用者判斷，原本的開侖版 pool4 保留，方便和 baseline 比較。
EXTRA = [dict(name="pool4chain", base="pool4", kind="chain", A=107.0, B=107.0)]


def build_control(csv_path):
    """用 Goal Force 自己的 dataset 產生每一列的控制訊號，回傳 (各列訊號, 合併後訊號)。"""
    import torch
    from src.goal_force.unified_dataset import ControlSignalDataset_Balls
    ds = ControlSignalDataset_Balls(base_path=os.path.dirname(csv_path), metadata_path=csv_path,
                                    is_validation_dataset=True, num_frames=81, height=480, width=832)
    ds.min_mass, ds.max_mass, ds.min_force, ds.max_force = 1.0, 4.0, 30.0, 400.0
    ds.min_indirect_force, ds.max_indirect_force = 30.0, 400.0
    sigs = [ds[i]["control_video"].float() for i in range(len(ds))]
    merged = torch.clamp(sum(sigs), 0, 1)
    return sigs, merged


def main():
    os.makedirs(IMGS, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    summary = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))
               if s["variant"] == "arrowA" and s["caption_type"] == "goal"}
    pct = (mi.FORCE - mi.MIN_F) / (mi.MAX_F - mi.MIN_F)
    travel = mi.W / 8 + (mi.W / 2 - mi.W / 8) * pct
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
        fontb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    except OSError:
        font = fontb = ImageFont.load_default()
    out = []
    scenes = [(sc, sc["name"], None) for sc in mi.SCENES]
    scenes += [(next(x for x in mi.SCENES if x["name"] == e["base"]), e["name"], e) for e in EXTRA]
    for sc, name, ex in scenes:
        s = summary[f"{sc['name']}_arrowA_goal"]
        a_ang, b_ang = s["arrow_angle"], s["text_angle"]  # arrowA 版：箭頭=A、文字=B
        kind = s["kind"]
        if ex:
            a_ang, b_ang, kind = ex["A"], ex["B"], ex["kind"]
        C, A, B = s["C"], s["A"], s["B"]
        img = f"{sc['name']}.png"
        shutil.copy(os.path.join(EXP, "01_baseline", "data", "images", img), os.path.join(IMGS, img))
        for ck in CAPS:
            cap = mi.caption(sc, kind, a_ang, b_ang, "arrowA") if ck == "goal" else mi.order_caption(sc)
            rows = []
            for P, t in [(A, a_ang), (B, b_ang)]:
                rows.append(dict(image=img, projectile_force_angle=-1.0, projectile_force_magnitude=-1.0,
                                 projectile_coordx=C[0], projectile_coordy=mi.H - C[1], projectile_mass=-1,
                                 target_indirect_force_angle=t, target_indirect_force_magnitude=mi.FORCE,
                                 target_coordx=P[0], target_coordy=mi.H - P[1], target_mass=-1,
                                 width=mi.W, height=mi.H, caption=cap))
            tag = f"{name}_dual_{ck}"
            path = os.path.join(DATA, f"{tag}.csv")
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
            out.append(dict(tag=tag, csv=path, caption=cap))
        # ---- 預覽：左 = 照片 + 兩支箭頭；右 = 真的合併控制訊號（81 幀疊加的軌跡）
        sigs, merged = build_control(os.path.join(DATA, f"{name}_dual_order.csv"))
        crop = Image.open(os.path.join(IMGS, img)).convert("RGB")
        pv = Image.new("RGB", (mi.W * 2, mi.H + 130), "white"); d = ImageDraw.Draw(pv)
        pv.paste(crop, (0, 0))
        for p, lab, col in [(C, "C " + sc["names"][0], (255, 255, 255)), (A, "A " + sc["names"][1], (0, 255, 0)),
                            (B, "B " + sc["names"][2], (255, 160, 0))]:
            d.ellipse([p[0] - 16, p[1] - 16, p[0] + 16, p[1] + 16], outline=col, width=3)
            d.text((p[0] + 19, p[1] - 16), lab, fill=col, font=fontb, stroke_width=2, stroke_fill="black")
        endA = mi.draw_arrow(d, tuple(A), a_ang, travel, (0, 255, 0))
        endB = mi.draw_arrow(d, tuple(B), b_ang, travel, (255, 160, 0))
        # 控制訊號：通道 1 在所有幀取最大值 → 光點走過的軌跡；第 0 幀加亮
        ch1 = merged[..., 1].numpy()                           # (81, 480, 832)
        trail = ch1.max(0); first = ch1[0]
        bg = np.asarray(crop).astype(np.float32) * 0.35
        heat = np.stack([trail * 255, trail * 120, first * 255], -1)
        right = np.clip(bg + heat, 0, 255).astype(np.uint8)
        pv.paste(Image.fromarray(right), (mi.W, 0))
        inA = 10 <= endA[0] <= mi.W - 10 and 10 <= endA[1] <= mi.H - 10
        inB = 10 <= endB[0] <= mi.W - 10 and 10 <= endB[1] <= mi.H - 10
        peak = float(merged[..., 1].max())
        lines = [f"{name} [{kind}]  DUAL GOAL  A {sc['names'][1]} {a_ang:.0f}° ({mi.dir_word(a_ang)}) in-frame={inA}   |   "
                 f"B {sc['names'][2]} {b_ang:.0f}° ({mi.dir_word(b_ang)}) in-frame={inB}   force {mi.FORCE:.0f} each",
                 f"right: real merged control signal, channel 1 (orange = blob path over 81 frames, pink = frame 0). "
                 f"rows={len(sigs)}, channel-0 max={float(merged[...,0].max()):.2f}, channel-1 max={peak:.2f}",
                 "caption (goal):  " + out[-2]["caption"],
                 "caption (order): " + out[-1]["caption"]]
        for i, ln in enumerate(lines):
            d.text((8, mi.H + 6 + i * 26), ln, fill="black", font=font)
        pv.save(os.path.join(PREV, f"{name}_dual.jpg"), quality=90)
        print(name, "A", a_ang, "B", b_ang, "inA", inA, "inB", inB)
    ims = [Image.open(os.path.join(PREV, f"{n}_dual.jpg")) for _, n, _ in scenes]
    w, h = ims[0].size
    sheet = Image.new("RGB", (w * 2, h * ((len(ims) + 1) // 2)), "white")
    for i, im_ in enumerate(ims):
        sheet.paste(im_, ((i % 2) * w, (i // 2) * h))
    sheet.resize((w, sheet.size[1] // 2)).save(os.path.join(PREV, "all_dual.jpg"), quality=88)


if __name__ == "__main__":
    main()
