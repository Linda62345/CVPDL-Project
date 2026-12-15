"""
Baseline 輸入產生器：裁切撞球照片 → 832x480，計算箭頭角度，輸出 Goal Force CSV 與預覽圖。

座標慣例
- scenes 裡的球心座標是「原圖像素、左上角原點」（在原圖上量的）。
- 角度一律是影像平面角度：0°=右、90°=上（Goal Force 的定義）。
- 寫進 CSV 時 y 轉成「左下角原點」（Goal Force 的規定）。

物理近似（影像平面 2D、等質量、無旋轉）
- 母球 C 以方向 v 撞上 A，接觸法線 n：A 沿 n 走，C 沿 v 去掉 n 分量後的方向走（和 n 垂直）。
- 接力：希望 n 指向 B。開侖：希望 C 的出射方向指向 B（或指向 B 對顆星的鏡像點）。
- 對 n 做 0.5° 的網格搜尋，取誤差最小、且切球角 < 80° 的解。
用法：python make_inputs.py   （輸出到 baseline/data、baseline/previews）
"""
import json, math, os, sys
from PIL import Image, ImageOps, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # twoGoal/
PHOTO_DIR = os.path.join(ROOT, "data", "photos")
DATA_DIR = os.path.join(HERE, "data")
IMG_DIR = os.path.join(DATA_DIR, "images")
PREV_DIR = os.path.join(HERE, "previews")
W, H = 832, 480
FORCE = 100.0
MIN_F, MAX_F = 30.0, 400.0  # 推論腳本寫死的正規化範圍

# ---------------------------------------------------------------- 場景定義
# name, photo index, 球心(原圖 px, 左上原點), 半徑(原圖 px), 結構, 顏色名, 擊球句, 備註
SCENES = [
    dict(name="pool1", photo=1, C=(760, 382), A=(518, 596), B=(1208, 676), r=39,
         kind="chain", names=("yellow", "red", "white"), strike="A cue stick strikes the yellow ball",
         override=dict(A=353.4, B=353.4, err=0.2, cut=69.2, feasible=True),
         note="母球改黃球（人和桿在黃球上）。11/29 使用者指出紅球應往右下（朝白球）＝接力。"
              "照片平面上看似做不到，但用桌面四邊做 homography 換到桌面座標後，黃→紅→白接力可行"
              "（切球角約 69°，若長邊判斷相反則約 30°）；紅球在畫面上的方向約 353°。"),
    dict(name="pool2", photo=2, C=(718, 682), A=(968, 460), B=(777, 244), r=32,
         kind="carom", names=("white", "red", "green"),
         a_desc="the red ball up and to the right of it", a_goal_desc="the red ball to the upper right of the cue ball",
         strike="A cue stick strikes the white cue ball", note="紅球選白球右上方那顆。"),
    dict(name="pool3", photo=3, C=(343, 207), A=(468, 151), B=(210, 174), r=10,
         kind="carom", cushion=((100, 30), (500, 75)),
         names=("white", "yellow", "red"), strike="A cue stick strikes the white cue ball",
         note="影像平面上無法直接開侖，需經上方顆星。原圖只有 526x350，放大後較糊。"),
    dict(name="pool4", photo=4, C=(477, 475), A=(897, 308), B=(846, 141), r=37,
         kind="auto", names=("white", "blue", "yellow"),
         strike="A cue stick strikes the white cue ball",
         note="白→藍的路徑很靠近粉紅球，可能擦到。"),
    dict(name="pool5", photo=5, C=(537, 818), A=(470, 482), B=(585, 420), r=28,
         kind="chain", names=("white", "brown", "teal"),
         strike="A cue stick strikes the white cue ball", note="直式照片，取中間橫條。"),
    dict(name="pool6b", photo=6, C=(820, 700), A=(555, 390), B=(120, 370), r=43,
         kind="chain", names=("white", "green", "black"),
         a_desc="the green ball on the left", a_goal_desc="the green ball on the left",
         strike="Another cue stick strikes the white cue ball",
         extra="The cue stick lying on the table stays still.",
         note="可行的替代路線。"),
    dict(name="pool7", photo=7, C=(938, 360), A=(718, 135), B=(539, 68), r=28,
         kind="chain", names=("white", "yellow", "red"),
         c_desc="the white cue ball next to the player's hand",
         strike="A cue stick strikes", note="畫面有兩顆白色系球；母球取靠近手的那顆。"),
    dict(name="pool8", photo=8, C=(546, 683), A=(827, 853), B=(415, 1145), r=60,
         kind="chain", names=("white", "red", "yellow"),
         strike="A cue stick strikes the white cue ball",
         note="透視很強。影像平面上 白→紅 與 紅→黃 差約 114°，直接接力做不到；保留使用者原意的方向。"),
]

# ---------------------------------------------------------------- 幾何工具
def vec(a, b):  # 影像座標 (y 向下) → 數學向量 (y 向上)
    return (b[0] - a[0], -(b[1] - a[1]))

def ang(v):
    return math.degrees(math.atan2(v[1], v[0])) % 360

def unit(t):
    return (math.cos(math.radians(t)), math.sin(math.radians(t)))

def adiff(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)

def norm(v):
    l = math.hypot(*v)
    return (v[0] / l, v[1] / l)

def mirror(p, l):  # 點 p 對直線 l 的鏡像（影像座標）
    (x1, y1), (x2, y2) = l
    dx, dy = x2 - x1, y2 - y1
    t = ((p[0] - x1) * dx + (p[1] - y1) * dy) / (dx * dx + dy * dy)
    fx, fy = x1 + t * dx, y1 + t * dy
    return (2 * fx - p[0], 2 * fy - p[1])

def seg_intersect(p, q, l):
    (x1, y1), (x2, y2) = l
    r = (q[0] - p[0], q[1] - p[1]); s = (x2 - x1, y2 - y1)
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-9: return None
    t = ((x1 - p[0]) * s[1] - (y1 - p[1]) * s[0]) / den
    return (p[0] + t * r[0], p[1] + t * r[1])

def solve(sc, kind):
    """回傳 (A 的箭頭角度, B 的移動角度, 誤差, 切球角, 額外點)"""
    C, A, B, r = sc["C"], sc["A"], sc["B"], sc["r"]
    target = B
    if kind == "carom" and sc.get("cushion"):
        target = mirror(B, sc["cushion"])
    best = None
    for i in range(720):
        tn = i * 0.5
        n = unit(tn)
        P = (A[0] - 2 * r * n[0], A[1] + 2 * r * n[1])  # 接觸時母球球心（影像座標）
        v = norm(vec(C, P))
        cos_cut = v[0] * n[0] + v[1] * n[1]
        if cos_cut <= math.cos(math.radians(80)):
            continue
        cut = math.degrees(math.acos(min(1, cos_cut)))
        if kind == "chain":
            err = adiff(tn, ang(vec(A, B)))
            bdir, extra = ang(vec(A, B)), None
        else:
            e = (v[0] - cos_cut * n[0], v[1] - cos_cut * n[1])
            if math.hypot(*e) < 1e-6:
                continue
            err = adiff(ang(e), ang(vec(P, target)))
            if sc.get("cushion"):
                hit = seg_intersect(P, target, sc["cushion"])
                bdir, extra = ang(vec(hit, B)), (P, hit)
            else:
                bdir, extra = ang(vec(P, B)), (P, None)
        if best is None or err < best[2]:
            best = (tn, bdir, err, cut, extra)
    return best

# ---------------------------------------------------------------- 裁切
def crop_box(im, pts, r):
    iw, ih = im.size
    ar = W / H
    if iw / ih >= ar:  # 寬圖：取滿高，水平置中於球
        ch, cw = ih, ih * ar
        cx = sum(p[0] for p in pts) / len(pts)
        x0 = min(max(cx - cw / 2, 0), iw - cw); y0 = 0
    else:  # 高圖：取滿寬，垂直置中於球
        cw, ch = iw, iw / ar
        ys = [p[1] for p in pts]
        cy = (min(ys) + max(ys)) / 2
        y0 = min(max(cy - ch / 2, 0), ih - ch); x0 = 0
    return (x0, y0, x0 + cw, y0 + ch)

DIR_WORDS = ["to the right", "to the upper right", "toward the top of the frame", "to the upper left",
             "to the left", "to the lower left", "toward the bottom of the frame", "to the lower right"]

def dir_word(t):
    return DIR_WORDS[int(((t + 22.5) % 360) // 45)]

def plan_caption(sc, kind, a_dir, b_dir, variant):
    """（保留給之後的「寫出規劃」條件）含接觸順序與打法。"""
    c, a, b = sc["names"]
    c_desc = sc.get("c_desc", f"the {c} ball" if c != "white" else "the white cue ball")
    strike = sc["strike"]
    first = f"{strike} {c_desc}" if strike.endswith("strikes") else strike
    a_desc = sc.get("a_desc", f"the {a} ball")
    a_txt = f", and the {a} ball moves {dir_word(a_dir)}" if variant == "arrowB" else ""
    b_txt = f", and the {b} ball moves {dir_word(b_dir)}" if variant == "arrowA" else ""
    s = f"{first}, which rolls across the table and hits {a_desc}{a_txt}. "
    if kind == "chain":
        s += f"The {a} ball then rolls into the {b} ball{b_txt}. "
    else:
        cn = "cue ball" if c == "white" else f"{c} ball"
        rail = " off the cushion" if sc.get("cushion") else ""
        s += f"The {cn} glances off and rebounds{rail} into the {b} ball{b_txt}. "
    if sc.get("extra"):
        s += sc["extra"] + " "
    return s + "The camera is static."

def caption(sc, kind, a_dir, b_dir, variant):
    """只寫目標：只推母球一次 + 兩顆目標球各自要往哪動。不寫接觸順序、打法。arrowA/arrowB 用同一句。"""
    c, a, b = sc["names"]
    c_desc = sc.get("c_desc", f"the {c} ball" if c != "white" else "the white cue ball")
    strike = sc["strike"]
    first = f"{strike} {c_desc}" if strike.endswith("strikes") else strike
    a_id = sc.get("a_goal_desc", f"the {a} ball")
    s = f"{first} once. As a result, {a_id} moves {dir_word(a_dir)}, and the {b} ball moves {dir_word(b_dir)}. "
    if sc.get("extra"):
        s += sc["extra"] + " "
    return s + "The camera is static."

def order_caption(sc):
    """只說接觸順序：母球推一次，先撞到 A，之後 B 被撞到（被誰撞不指定，讓模型自己決定）。不寫方向。"""
    c, a, b = sc["names"]
    c_desc = sc.get("c_desc", f"the {c} ball" if c != "white" else "the white cue ball")
    strike = sc["strike"]
    first = f"{strike} {c_desc}" if strike.endswith("strikes") else strike
    cn = "cue ball" if c == "white" else f"{c} ball"
    a_id = sc.get("a_goal_desc", f"the {a} ball")
    s = f"{first} once. The {cn} hits {a_id} first, and then the {b} ball is hit. "
    if sc.get("extra"):
        s += sc["extra"] + " "
    return s + "The camera is static."

CAPTIONS = {"goal": "只寫目標方向", "order": "只寫接觸順序"}

def draw_arrow(d, p, t, length, col):
    u = unit(t); end = (p[0] + length * u[0], p[1] - length * u[1])
    d.line([p, end], fill=col, width=4)
    for h in (unit(t + 150), unit(t - 150)):
        d.line([end, (end[0] + 18 * h[0], end[1] - 18 * h[1])], fill=col, width=4)
    return end

def draw_dashed(d, p, t, length, col):
    u = unit(t)
    for k in range(0, length, 12):
        d.line([(p[0] + k * u[0], p[1] - k * u[1]), (p[0] + (k + 7) * u[0], p[1] - (k + 7) * u[1])], fill=col, width=4)

# ---------------------------------------------------------------- 主程式
VARIANTS = ("arrowA", "arrowB")

def main():
    import csv
    os.makedirs(IMG_DIR, exist_ok=True); os.makedirs(PREV_DIR, exist_ok=True)
    photos = {int(f.rsplit("_", 1)[1].split(".")[0]): os.path.join(PHOTO_DIR, f)
              for f in os.listdir(PHOTO_DIR) if f.lower().endswith(".jpg")}
    pct = (FORCE - MIN_F) / (MAX_F - MIN_F)
    travel = W / 8 + (W / 2 - W / 8) * pct  # 控制訊號光點移動距離（px）
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
        fontb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    except OSError:
        font = fontb = ImageFont.load_default()
    summary = []
    for sc in SCENES:
        kind = sc["kind"]
        if kind == "auto":  # 兩種都算，取切球角較接近 45° 的
            cands = [(k, solve(sc, k)) for k in ("chain", "carom")]
            kind, sol = min(cands, key=lambda kv: kv[1][2] + 0.3 * abs(kv[1][3] - 45))
        else:
            sol = solve(sc, kind)
        a_ang, b_ang, err, cut, extra = sol
        feasible = err <= 10
        if sc.get("override"):  # 用桌面座標（homography）解出的結果覆蓋影像平面的近似
            o = sc["override"]; a_ang, b_ang, err, cut, feasible = o["A"], o["B"], o["err"], o["cut"], o["feasible"]
        if not feasible and kind == "chain" and not sc.get("override"):  # 做不到：保留使用者原意（A 朝 B）
            a_ang = ang(vec(sc["A"], sc["B"]))
        im = ImageOps.exif_transpose(Image.open(photos[sc["photo"]])).convert("RGB")
        box = crop_box(im, [sc["C"], sc["A"], sc["B"]], sc["r"])
        s = W / (box[2] - box[0])
        T = lambda p: ((p[0] - box[0]) * s, (p[1] - box[1]) * s)
        crop = im.crop(tuple(round(v) for v in box)).resize((W, H), Image.LANCZOS)
        img_name = f"{sc['name']}.png"
        crop.save(os.path.join(IMG_DIR, img_name))
        C, A, B = T(sc["C"]), T(sc["A"]), T(sc["B"])
        for variant, capkind in [(v, ck) for v in VARIANTS for ck in CAPTIONS]:
            tgt, tgt_ang = (A, a_ang) if variant == "arrowA" else (B, b_ang)
            txt_pt, txt_ang = (B, b_ang) if variant == "arrowA" else (A, a_ang)
            cap = caption(sc, kind, a_ang, b_ang, variant) if capkind == "goal" else order_caption(sc)
            row = dict(image=img_name, projectile_force_angle=-1.0, projectile_force_magnitude=-1.0,
                       projectile_coordx=round(C[0]), projectile_coordy=round(H - C[1]), projectile_mass=-1,
                       target_indirect_force_angle=round(tgt_ang, 1), target_indirect_force_magnitude=FORCE,
                       target_coordx=round(tgt[0]), target_coordy=round(H - tgt[1]), target_mass=-1,
                       width=W, height=H, caption=cap)
            tag = f"{sc['name']}_{variant}_{capkind}"
            with open(os.path.join(DATA_DIR, f"{tag}.csv"), "w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=list(row)); wr.writeheader(); wr.writerow(row)
            # ---------------- 預覽圖
            pv = Image.new("RGB", (W, H + 150), "white"); pv.paste(crop, (0, 0)); d = ImageDraw.Draw(pv)
            rr = max(sc["r"] * s, 8) + 6
            for p, lab, col in [(C, "C " + sc["names"][0], (255, 255, 255)), (A, "A " + sc["names"][1], (0, 255, 0)),
                                (B, "B " + sc["names"][2], (255, 160, 0))]:
                d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], outline=col, width=3)
                d.text((p[0] + rr + 3, p[1] - rr), lab, fill=col, font=fontb, stroke_width=2, stroke_fill="black")
            if kind == "carom" and extra:  # 規劃路徑（細線）
                P, hit = extra
                d.line([C, T(P)] + ([T(hit)] if hit else []) + [B], fill=(255, 255, 255), width=1)
            else:
                d.line([C, A, B], fill=(255, 255, 255), width=1)
            end = draw_arrow(d, tgt, tgt_ang, travel, (0, 255, 0))      # 控制訊號：綠色實線箭頭
            if capkind == "goal":
                draw_dashed(d, txt_pt, txt_ang, 90, (255, 160, 0))      # 只在文字裡：橘色虛線
            in_frame = 10 <= end[0] <= W - 10 and 10 <= end[1] <= H - 10
            flag = "OK" if feasible else "INFEASIBLE in image plane"
            ball = lambda i: sc["names"][i]
            lines = [f"{tag}  [{kind}]  ARROW on {'A ' + ball(1) if variant == 'arrowA' else 'B ' + ball(2)} {tgt_ang:.0f}°  force {FORCE:.0f}"
                     + (f"  | text only: {'B ' + ball(2) if variant == 'arrowA' else 'A ' + ball(1)} {txt_ang:.0f}° = \"{dir_word(txt_ang)}\"" if capkind == "goal" else "  | caption: contact order only, no directions"),
                     f"plan check: {flag} (err {err:.0f}°, cut {cut:.0f}°)   arrow end in frame: {in_frame}",
                     "caption:"]
            cur = ""
            for w_ in cap.split():
                if len(cur) + len(w_) > 110: lines.append("  " + cur); cur = ""
                cur += w_ + " "
            lines.append("  " + cur)
            for i, ln in enumerate(lines):
                d.text((8, H + 6 + i * 22), ln, fill="black", font=font)
            pv.save(os.path.join(PREV_DIR, f"{tag}.jpg"), quality=92)
            summary.append(dict(name=tag, scene=sc["name"], variant=variant, caption_type=capkind, kind=kind,
                                arrow_ball=("A" if variant == "arrowA" else "B"), arrow_angle=round(tgt_ang, 1),
                                text_ball=("B" if variant == "arrowA" else "A"), text_angle=round(txt_ang, 1),
                                text_word=dir_word(txt_ang), err=round(err, 1), cut=round(cut, 1), feasible=feasible,
                                arrow_end_in_frame=in_frame, crop_box=[round(v) for v in box],
                                C=[round(v) for v in C], A=[round(v) for v in A], B=[round(v) for v in B],
                                caption=cap, plan_caption=plan_caption(sc, kind, a_ang, b_ang, variant), note=sc["note"]))
    with open(os.path.join(HERE, "scenes_summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    for v in [f"{v}_{ck}" for v in VARIANTS for ck in CAPTIONS]:  # 每個版本一張總覽
        ims = [Image.open(os.path.join(PREV_DIR, f"{sc['name']}_{v}.jpg")) for sc in SCENES]
        w, h = ims[0].size
        sheet = Image.new("RGB", (w * 3, h * ((len(ims) + 2) // 3)), "white")
        for i, im_ in enumerate(ims): sheet.paste(im_, ((i % 3) * w, (i // 3) * h))
        sheet.save(os.path.join(PREV_DIR, f"all_{v}.jpg"), quality=88)
    for s_ in summary:
        print(f"{s_['name']:20s} {s_['kind']:5s} arrow {s_['arrow_ball']}={s_['arrow_angle']:6.1f}  text {s_['text_ball']}={s_['text_angle']:6.1f} "
              f"({s_['text_word']})  feasible={s_['feasible']} in_frame={s_['arrow_end_in_frame']}")

if __name__ == "__main__":
    main()
