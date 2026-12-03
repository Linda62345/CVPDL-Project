"""骨牌外觀修復 v2：先用像素證據確定哪些骨牌真的壞了（detect.py），再依瑕疵類型修。

  post_rest（靜止後才糊掉／融化／消失）
     anchor      把「靜止那一幀」的像素沿用到之後每一幀（鏡頭固定、骨牌靜止 → 物理上正確），
                 被其他正在動的骨牌擋住的地方不動。不需要生成模型。
     vace_ref    對照：VACE，reactive 區域放壞掉的像素，參考圖 = 第 0 幀正面（舊 fixed_ref）
     vace_inpaint對照：VACE 純 inpaint（區域塗灰，沒有外觀資訊）
  shape（倒下過程中就變形，沒有好的靜止畫面可以沿用）
     fixed_ref   VACE，參考圖 = 第 0 幀正面裁切；只修這張骨牌從倒下前 2 幀起的區域
     inpaint     VACE 純 inpaint
     none        不修

沒有偵測到瑕疵 → 輸出和輸入逐像素相同（不會「修壞」）。

  python fix.py --video v.mp4 --tracks v_tracks.npz --out fixed.mp4 [--post anchor] [--shape fixed_ref]
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video, write_video, load_tracks  # noqa: E402
from detect import detect, moving_flags, occluders, _region, _gray  # noqa: E402


def feather(mask, k=7):
    return cv2.GaussianBlur(mask.astype(np.float32), (k, k), 0)


def anchor(frames, masks, recs, mv):
    """post_rest 瑕疵：靜止那一幀的像素沿用到之後。回傳 (新 frames, 每幀修改區域)。"""
    out = [f.copy() for f in frames]
    T = len(frames)
    region = np.zeros((T,) + frames[0].shape[:2], np.float32)
    for r in recs:
        if r["type"] != "post_rest":
            continue
        i, t0 = r["id"], r["rest"]
        R = _region(masks[t0, i], 5)
        src = frames[t0].astype(np.float32)
        for u in range(t0 + 1, T):
            P = R & ~occluders(masks, mv, u, i, 3)
            a = feather(P)[..., None]
            out[u] = (src * a + out[u].astype(np.float32) * (1 - a)).clip(0, 255).astype(np.uint8)
            region[u] = np.maximum(region[u], a[..., 0])
    return out, region


def vace_mask(masks, recs, T, kind, start_key, pad=6):
    """VACE 修復遮罩：指定類型的骨牌，從 start 起每幀的遮罩（靜止後用靜止遮罩）聯集，膨脹後羽化。"""
    H, W = masks.shape[2:]
    rm = np.zeros((T, H, W), np.float32)
    for r in recs:
        if r["type"] != kind:
            continue
        i = r["id"]
        start = max(0, r[start_key] - (2 if kind == "shape" else -1))
        for t in range(start, T):
            m = masks[t, i].copy()
            if r["rest"] >= 0 and t >= r["rest"]:
                m |= masks[r["rest"], i]
            rm[t] = np.maximum(rm[t], _region(m, pad))
    for t in range(T):
        if rm[t].any():
            rm[t] = np.maximum(feather(rm[t], 9), rm[t] * 0.999)
    return rm


def composite(base, gen, m):
    return [(g.astype(np.float32) * k[..., None] + b.astype(np.float32) * (1 - k[..., None])).clip(0, 255).astype(np.uint8)
            for b, g, k in zip(base, gen, m)]


def _bottom_center(m):
    ys, xs = np.nonzero(m)
    return np.array([xs.mean(), ys.max()], np.float32)


MAX_PARTNERS = 2


def track_ok(masks, rec, max_jump=1.5, min_iou=0.3):
    """來源骨牌的追蹤可信嗎：倒下到靜止之間，相鄰兩幀遮罩面積變化 < max_jump 倍、IoU > min_iou（沒有和鄰居交換）。"""
    j = rec["id"]
    for t in range(max(1, rec["fall"] - 2), rec["rest"] + 1):
        a, b = masks[t - 1, j], masks[t, j]
        sa, sb = a.sum(), b.sum()
        if sa < 10 or sb < 10 or max(sa, sb) > max_jump * min(sa, sb) or (a & b).sum() / max(1, (a | b).sum()) < min_iou:
            return False
    return True


def clean_plate(frames, masks, i, mv, T, dil=4):
    """背景板：每個像素取「最後一個沒被骨牌 i、也沒被正在動的骨牌蓋住」的幀（鏡頭固定，背景不變）。
    回傳 plate (H,W,3) 與 known (H,W) bool（從來沒露出來過的像素 = False，之後用 inpaint 補）。"""
    H, W = frames[0].shape[:2]
    plate = np.zeros((H, W, 3), np.uint8)
    known = np.zeros((H, W), bool)
    k = np.ones((2 * dil + 1, 2 * dil + 1), np.uint8)
    for t in range(T - 1, -1, -1):
        cover = cv2.dilate(masks[t, i].astype(np.uint8), k) > 0
        for j in np.nonzero(mv[t])[0]:
            if j != i:
                cover |= cv2.dilate(masks[t, j].astype(np.uint8), k) > 0
        # 也要求這個像素在前後幀都沒變（排除遮罩沒蓋到的動態模糊）
        g = frames[t].astype(np.int16)
        still = np.ones((H, W), bool)
        for t2 in (t - 1, t + 1):
            if 0 <= t2 < T:
                still &= np.abs(frames[t2].astype(np.int16) - g).max(-1) < 8
        new = ~cover & ~known & still
        plate[new] = frames[t][new]
        known |= new
        if known.all():
            break
    return plate, known


def transplant(frames, out, masks, init, recs, T, mv):
    """shape 瑕疵：把鏈上最近、沒壞的骨牌「整段倒下過程」的真實像素，搬到壞掉的骨牌位置。

    對齊：兩張骨牌第 0 幀（直立）的底部中點對齊，依直立高度比例縮放（近大遠小）。
    時間：來源骨牌從它倒下前 2 幀開始的畫面，對應到壞骨牌倒下前 2 幀開始；來源靜止後就停在靜止畫面。
    先把壞骨牌挖掉、用背景板（其他幀露出來的真實背景）補，從沒露出來的像素才用 inpaint；
    再把來源骨牌貼上；其他骨牌的遮罩不覆蓋（它們在前面）。
    回傳 (frames, changed, hole)：hole = 只能 inpaint 的像素（之後可交給 VACE 補細節）。
    """
    H, W = frames[0].shape[:2]
    changed = np.zeros((T, H, W), np.float32)
    hole = np.zeros((T, H, W), np.float32)
    copy = np.zeros((T, H, W), np.float32)
    erased = np.zeros((T, H, W), np.float32)
    good = [r for r in recs if r["type"] is None and r["rest"] >= 0]
    for r in recs:
        if r["type"] != "shape":
            continue
        i = r["id"]
        if init[i].sum() < 10 or not good:
            continue
        bi = _bottom_center(init[i])
        cands = [g for g in good if g["id"] != i and track_ok(masks, g)] or [g for g in good if g["id"] != i]
        src = min(cands, key=lambda g: np.linalg.norm(_bottom_center(init[g["id"]]) - bi))
        j = src["id"]
        bj = _bottom_center(init[j])
        s = float(np.ptp(np.nonzero(init[i])[0]) + 1) / float(np.ptp(np.nonzero(init[j])[0]) + 1)
        M = np.float32([[s, 0, bi[0] - s * bj[0]], [0, s, bi[1] - s * bj[1]]])
        plate, known = clean_plate(frames, masks, i, mv, T)
        r["transplant_from"] = int(j)
        r["plate_known_frac"] = None
        t_i, t_j = max(0, r["fall"] - 2), max(0, src["fall"] - 2)
        # 追蹤和 i 交換過的鄰居：倒下途中 SAM2 可能把變形的 i 標成它，這段時間一起挖掉（它靜止後再恢復）
        rest_of = {g["id"]: g["rest"] for g in recs}
        end_i = r["rest"] if r["rest"] >= 0 else T
        partners = []
        for g in recs:
            k = g["id"]
            if k == i or track_ok(masks, g) if g["rest"] >= 0 else k == i:
                continue
            if any((_region(masks[t, i], 4) & masks[t, k]).any() for t in range(t_i, end_i)):
                partners.append(k)
        r["swap_partners"] = partners
        if len(partners) > MAX_PARTNERS:
            # 和太多鄰居交換 = 追蹤本身失敗（常見：SAM2 把一整排骨牌併成一個遮罩），不是骨牌真的變形 → 不修
            r["skipped"] = f"unreliable tracking ({len(partners)} swap partners)"
            continue
        for t in range(t_i, T):
            tau = min(t_j + (t - t_i), src["rest"])
            others = np.zeros((H, W), bool)
            for k in range(masks.shape[1]):
                if k != i:
                    others |= masks[t, k]
            m_bad = masks[t, i] | (masks[r["rest"], i] if r["rest"] >= 0 and t >= r["rest"] else masks[t, i])
            for k in partners:
                if t < (rest_of.get(k, -1) if rest_of.get(k, -1) >= 0 else T) and t < end_i:
                    m_bad = m_bad | masks[t, k]
                    others &= ~masks[t, k]
            bad = _region(m_bad, 4) & ~others
            img = out[t].copy()
            if bad.any():
                img[bad & known] = plate[bad & known]
                unk = bad & ~known
                if unk.any():
                    img = cv2.inpaint(img, unk.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)
                    hole[t] = np.maximum(hole[t], unk)
                if r["plate_known_frac"] is None:
                    r["plate_known_frac"] = round(float((bad & known).sum() / bad.sum()), 3)
            sm = cv2.erode(masks[tau, j].astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
            layer = cv2.warpAffine(frames[tau], M, (W, H), flags=cv2.INTER_LINEAR)
            a = cv2.warpAffine(cv2.GaussianBlur(sm, (5, 5), 0), M, (W, H))
            a = a * ~others
            img = (layer * a[..., None] + img.astype(np.float32) * (1 - a[..., None])).clip(0, 255).astype(np.uint8)
            region = np.maximum(feather(bad), a)
            out[t] = (img.astype(np.float32) * region[..., None] + out[t].astype(np.float32) * (1 - region[..., None])).clip(0, 255).astype(np.uint8)
            changed[t] = np.maximum(changed[t], region)
            copy[t] = np.maximum(copy[t], a)
            erased[t] = np.maximum(erased[t], bad)
    return out, changed, hole, copy, erased



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--post", default="anchor", choices=["anchor", "vace_ref", "vace_inpaint", "none"])
    ap.add_argument("--shape", default="fixed_ref", choices=["fixed_ref", "inpaint", "transplant", "transplant_vace", "none"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--vram_limit", type=float, default=10.0)
    ap.add_argument("--save_debug", action="store_true")
    ap.add_argument("--static_ids", type=int, nargs="*", default=[],
                    help="子題 2：第一回合已倒下、這回合應保持靜止的骨牌 ID")
    args = ap.parse_args()
    t_start = time.time()

    frames, fps = read_video(args.video)
    masks, init = load_tracks(args.tracks)
    T = min(len(frames), masks.shape[0])
    frames, masks = frames[:T], masks[:T]
    recs = detect(frames, masks, init, args.static_ids)
    flagged = [r for r in recs if r["type"]]
    mv = moving_flags(_gray(frames), masks)

    out = [f.copy() for f in frames]
    changed = np.zeros((T,) + frames[0].shape[:2], np.float32)
    if args.post == "anchor":
        out, changed = anchor(frames, masks, flagged, mv)

    hole = None
    if args.shape in ("transplant", "transplant_vace"):
        out, ch, hole, copy, erased = transplant(frames, out, masks, init, flagged + [r for r in recs if not r["type"]], T, mv)
        changed = np.maximum(changed, ch)

    jobs = []   # (VACE 遮罩, 方法)
    if args.post in ("vace_ref", "vace_inpaint"):
        jobs.append((vace_mask(masks, flagged, T, "post_rest", "rest"), args.post.split("_")[1]))
    if args.shape in ("fixed_ref", "inpaint"):
        jobs.append((vace_mask(masks, flagged, T, "shape", "onset"), "ref" if args.shape == "fixed_ref" else "inpaint"))
    if args.shape == "transplant_vace" and hole is not None and erased.max() > 0:
        # 挖掉的區域（背景）+ 搬來骨牌的邊緣交給 VACE 重新生成（以目前畫面為提示），搬來骨牌的內部保留真實像素
        hm = np.zeros_like(erased)
        k5 = np.ones((5, 5), np.uint8)
        for t in range(T):
            if erased[t].any() or copy[t].any():
                c = (copy[t] > 0.5).astype(np.uint8)
                inner = cv2.erode(c, k5, iterations=2)
                d = cv2.dilate(((erased[t] > 0.5) | (c > 0)).astype(np.uint8), k5) & (1 - inner)
                hm[t] = np.maximum(feather(d, 7) * (1 - inner), d * 0.999)
        jobs.append((hm, "hint"))
    jobs = [(m, k) for m, k in jobs if m.max() > 0]

    if jobs:
        from repair import load_vace, run_vace, build_textures, ref_sheet
        Tv = ((T - 1) // 4) * 4 + 1          # Wan 需要 4k+1 幀；多出來的尾巴沿用最後一幀的生成結果
        pipe = load_vace(args.vram_limit)
        texes = [t for t in build_textures(frames[0], init) if t is not None]
        ref = ref_sheet(texes)
        for rm, kind in jobs:
            vin = []
            for f, m in zip(out[:Tv], rm[:Tv]):
                g = f.copy()
                if kind == "inpaint":
                    g[m > 0.5] = 127
                vin.append(g)
            gen = run_vace(pipe, vin, rm[:Tv], ref if kind in ("ref", "hint") else None,
                           __import__("repair").DEFAULT_PROMPT, args.seed, args.steps)
            gen = gen + [gen[-1]] * (T - Tv)
            out = composite(out, gen, rm)
            changed = np.maximum(changed, rm)

    if changed.max() == 0:
        import shutil   # 沒有瑕疵：原檔照抄，逐位元相同
        shutil.copyfile(args.video, args.out)
    else:
        write_video(args.out, out, fps, quality=10)
    base = os.path.splitext(args.out)[0]
    if args.save_debug:
        write_video(base + "_mask.mp4", [(np.repeat(c[..., None], 3, -1) * 255).astype(np.uint8) for c in changed], fps)
    meta = dict(video=os.path.basename(args.video), post=args.post, shape=args.shape, seed=args.seed, steps=args.steps,
                flagged=[{k: r[k] for k in ("id", "type", "rest", "onset", "transplant_from", "swap_partners", "plate_known_frac", "skipped") if k in r} for r in flagged],
                changed_frac=float((changed > 0.5).mean()), sec=round(time.time() - t_start, 1))
    json.dump(dict(meta, detections=recs), open(base + ".json", "w"), indent=1)
    print("[fix]", json.dumps(meta))


if __name__ == "__main__":
    main()
