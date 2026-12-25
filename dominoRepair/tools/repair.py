"""骨牌外觀修復（子題 1 的方法 B / C / D）。

所有方法共用：同一份原版影片、同一份 SAM2 tracks、同一個修復遮罩、同一個 seed 與 prompt，
只改「參考」與「提示」：

  fixed_ref    B ：VACE，reactive 區域放原版像素，參考圖 = 第 0 幀正面裁切拼貼（固定正面參考）
  pose_ref     C1：VACE，reactive 區域放原版像素，參考圖 = 依倒下姿態渲染的骨牌（姿態對應參考）
  pose_hint    C2：VACE，reactive 區域放「依當下姿態變形的正面貼圖」，參考圖同 C1
  paste        D ：不生成，直接把依姿態變形的正面貼圖貼回去（已知幾何渲染的上限/下限對照）
  paste_vace   D+：先貼圖，再用 VACE 以較低 denoising_strength 統一光影

最後都把 VACE 輸出只合成回修復遮罩內（遮罩外與原版逐像素相同），保證球、桌面等動作不被改。

用法（goal-force venv）：
  python repair.py --video orig.mp4 --tracks orig_tracks.npz --method pose_hint --out out.mp4
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GF, read_video, write_video  # noqa: E402
from common import load_tracks  # noqa: E402
from evaluate import per_domino_states, fall_times, geom, rest_bad  # noqa: E402

VACE_DIR = os.path.join(GF, "models", "Wan-AI", "Wan2.1-VACE-1.3B")
T2V_DIR = os.path.join(GF, "models", "Wan-AI", "Wan2.1-T2V-1.3B")
TABLE_RGB = (95, 150, 140)
USE_REST_POSE = True  # --no_rest_pose 關掉（消融）  # 撞球桌布顏色，參考圖背景用

DEFAULT_PROMPT = ("A row of ivory dominoes with sharp black pips toppling in a chain reaction on a green pool "
                  "table. Every domino is a rigid, crisp rectangular block that keeps its shape after it falls.")
NEG_PROMPT = ("blurry, melting, deformed, distorted, morphing, disappearing objects, smeared texture, "
              "low quality, artifacts, extra objects")


# ---------------------------------------------------------------- 幾何：正面貼圖與姿態變形

def ordered_box(mask):
    """mask 的最小外接矩形四角，排成 (長邊方向) 上左、上右、下右、下左，以及長寬。"""
    ys, xs = np.nonzero(mask)
    pts = np.stack([xs, ys], 1).astype(np.float32)
    rect = cv2.minAreaRect(pts)
    box = cv2.boxPoints(rect)  # 4x2
    # 讓 box[0]->box[1] 是短邊、box[1]->box[2] 是長邊
    if np.linalg.norm(box[1] - box[0]) > np.linalg.norm(box[2] - box[1]):
        box = np.roll(box, -1, axis=0)
    # 讓第一個角在「上方」（y 較小的短邊）
    short1 = (box[0] + box[1]) / 2
    short2 = (box[2] + box[3]) / 2
    if short1[1] > short2[1]:
        box = np.roll(box, 2, axis=0)
    w = float(np.linalg.norm(box[1] - box[0]))
    h = float(np.linalg.norm(box[2] - box[1]))
    return box.astype(np.float32), w, h


def fit_quad(mask):
    """把遮罩擬合成四邊形（透視下骨牌的一個面是一般四邊形，不是旋轉矩形）。
    角的順序同 ordered_box：[0]->[1] 短邊、[1]->[2] 長邊、第一條短邊在上方。擬合失敗就退回最小外接矩形。"""
    m = mask.astype(np.uint8)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return ordered_box(mask)
    hull = cv2.convexHull(max(cnts, key=cv2.contourArea))
    peri = cv2.arcLength(hull, True)
    quad = None
    for eps in np.linspace(0.01, 0.12, 23):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            quad = ap[:, 0, :].astype(np.float32)
            break
    if quad is None or cv2.contourArea(quad) < 0.7 * m.sum():
        return ordered_box(mask)
    # 逆時針/順時針統一成順時針（影像座標）
    if cv2.contourArea(quad, oriented=True) < 0:
        quad = quad[::-1].copy()
    L = [np.linalg.norm(quad[(k + 1) % 4] - quad[k]) for k in range(4)]
    if L[0] + L[2] > L[1] + L[3]:          # 讓 0->1、2->3 是短邊
        quad = np.roll(quad, -1, axis=0)
    if (quad[0] + quad[1])[1] > (quad[2] + quad[3])[1]:
        quad = np.roll(quad, 2, axis=0)
    w = float(np.linalg.norm(quad[1] - quad[0]))
    h = float(np.linalg.norm(quad[2] - quad[1]))
    return quad.astype(np.float32), w, h


def front_texture(frame, mask, out_w=40, out_h=80):
    """從第 0 幀把一張骨牌的正面拉成直立長方形貼圖（用四邊形擬合，避免裁到旁邊的球）。"""
    box, w, h = fit_quad(mask)
    dst = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]], np.float32)
    M = cv2.getPerspectiveTransform(box, dst)
    tex = cv2.warpPerspective(frame, M, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return clean_texture(tex)


def contamination(frame, mask):
    """骨牌正面裁切裡「不是米白也不是黑點」的比例（被球等物體擋住的程度）。"""
    box, _, _ = fit_quad(mask)
    M = cv2.getPerspectiveTransform(box, np.float32([[0, 0], [39, 0], [39, 79], [0, 79]]))
    raw = cv2.warpPerspective(frame, M, (40, 80))
    hsv = cv2.cvtColor(raw, cv2.COLOR_RGB2HSV)
    h, sat, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    # 飽和、色相不是米白的像素（紅球、桌布）；黑點（低亮度）不算
    off = ((h < 8) | (h > 40)) & (sat > 60) & (v > 40)
    return float(off.mean()) if mask.sum() >= 10 else 1.0


def build_textures(frame, init, max_contam=0.08):
    """每張骨牌的正面貼圖；被擋住太多（例如紅球貼著第一張骨牌）就借最近、乾淨的鄰居的貼圖。"""
    N = init.shape[0]
    contam = np.array([contamination(frame, init[i]) for i in range(N)])
    base = np.median(contam[contam < 1])
    texes = [front_texture(frame, init[i]) if init[i].sum() >= 10 else None for i in range(N)]
    cent = [np.argwhere(init[i]).mean(0) if init[i].sum() >= 10 else np.array([1e9, 1e9]) for i in range(N)]
    for i in range(N):
        if texes[i] is None or contam[i] > base + max_contam:
            cands = [j for j in range(N) if j != i and texes[j] is not None and contam[j] <= base + max_contam]
            if cands:
                j = min(cands, key=lambda j: np.linalg.norm(cent[j] - cent[i]))
                texes[i] = texes[j].copy()
    return texes


def clean_texture(tex):
    """貼圖裡不是骨牌的顏色（旁邊的紅球、桌布）用 inpaint 補掉：只留米白色與黑點。"""
    hsv = cv2.cvtColor(tex, cv2.COLOR_RGB2HSV)
    h, sat, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    cream = (h >= 8) & (h <= 40) & (sat <= 150) & (v >= 90)
    dark = v < 90
    bad = ~(cream | dark)
    if 0 < bad.mean() < 0.5:
        bad = cv2.dilate(bad.astype(np.uint8), np.ones((3, 3), np.uint8))
        tex = cv2.inpaint(tex, bad, 3, cv2.INPAINT_TELEA)
    return tex


def render_at(tex, mask_t, shape):
    """把正面貼圖用 homography 變形到第 t 幀骨牌遮罩擬合的四邊形（已知幾何的簡化渲染）。回傳 (rgb, alpha)。"""
    box, _, _ = fit_quad(mask_t)
    th, tw = tex.shape[:2]
    src = np.array([[0, 0], [tw - 1, 0], [tw - 1, th - 1], [0, th - 1]], np.float32)
    M = cv2.getPerspectiveTransform(src, box)
    H, W = shape[:2]
    rgb = cv2.warpPerspective(tex, M, (W, H), flags=cv2.INTER_CUBIC)
    alpha = cv2.warpPerspective(np.full((th, tw), 255, np.uint8), M, (W, H), flags=cv2.INTER_LINEAR)
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8))   # 去掉邊緣插值的暗線
    return rgb, alpha.astype(np.float32) / 255.0


# ---------------------------------------------------------------- 修復遮罩

def build_repair_masks(masks, init, margin_frames=2, dilate=6, static_ids=(), scope="bad", min_bad=3):
    """每幀要修的區域：已開始倒下（或消失／變形）的骨牌的遮罩；消失的骨牌用最後一個好的遮罩。

    還沒動的骨牌不碰，這樣倒塌順序不會被修復過程改到。
    回傳 rmask (T,H,W) float32 0..1（已羽化）、per-domino 使用的遮罩 used (T,N,H,W) bool。
    """
    T, N, H, W = masks.shape
    st = per_domino_states(masks, init)
    ft = fall_times(st["fallen"])
    st["rest"] = rest_poses(masks, st, init)
    for i in static_ids:          # 子題 2：第一回合已倒下的骨牌，第 0 幀就是靜止姿態
        if init[i].sum() >= 10:
            st["rest"][i] = (0, init[i])
            ft[i] = 0
    bad = st["lost"] | st["deformed"]
    used = np.zeros_like(masks)
    active = np.zeros((T, N), bool)
    is_bad = rest_bad(st, T, min_bad)
    for i in range(N):
        first_bad = T
        if is_bad[i]:
            # 持續壞掉的第一幀：從這幀起到最後，壞掉幀的比例 ≥ 50%（避開倒下途中被遮住的短暫凹陷）
            for t0 in range(T):
                if bad[t0, i] and bad[t0:, i].mean() >= 0.5:
                    first_bad = t0
                    break
            # 持續性先驗（考慮狀態）：壞掉的骨牌從第一個壞掉的幀起姿態固定。
            #   沒倒下的骨牌 → 壞掉前最後一個好的遮罩（站著）
            #   倒下的骨牌   → 最後一個好的「倒下」遮罩；沒有的話借鏈上最近、沒壞的鄰居的停住姿態（平移過來）
            if USE_REST_POSE and first_bad < T and (i not in st["rest"] or st["rest"][i][0] > first_bad):
                if ft[i] < 0:
                    st["rest"][i] = (first_bad, last_good(masks, st, init, max(0, first_bad - 1), i))
                else:
                    pose = None
                    for tt in range(T - 1, -1, -1):
                        if st["fallen"][tt, i] and not bad[tt, i] and masks[tt, i].sum() >= 10:
                            pose = masks[tt, i]
                            break
                    if pose is None:
                        pose = neighbor_rest_pose(i, masks, init, st, is_bad)
                    if pose is None:
                        pose = last_good(masks, st, init, max(0, first_bad - 1), i)
                    # 倒下姿態不能早於骨牌自己倒下的時間（否則會改到倒塌順序）；在那之前用它自己最後一個好的遮罩
                    st["rest"][i] = (max(first_bad, int(ft[i]) + 2), pose)
        if scope == "fallen" or i in static_ids:
            # 所有倒下的骨牌都重畫（從倒下前 margin 幀開始）
            start = (ft[i] - margin_frames if ft[i] > 0 else 0) if ft[i] >= 0 else T
            start = max(0, min(start, first_bad))
        else:
            # scope="bad"（預設，最小介入）：只修「真的壞掉」的骨牌（≥ min_bad 幀 lost/deformed），
            # 從第一個壞掉的幀前 margin 幀修到最後；沒壞的骨牌和 Goal Force 原版逐像素相同
            start = max(0, first_bad - margin_frames) if first_bad < T else T
        lg = None
        for t in range(T):
            g = geom(masks[t, i])
            good = g is not None and not st["lost"][t, i] and not st["deformed"][t, i]
            if good:
                lg = masks[t, i]
            if t < start:
                continue
            active[t, i] = True
            m = masks[t, i]
            if st["lost"][t, i] or st["deformed"][t, i]:
                m = m | (lg if lg is not None else init[i])
            if USE_REST_POSE and i in st["rest"] and t >= st["rest"][i][0]:
                m = m | st["rest"][i][1]
            used[t, i] = m
    k = np.ones((dilate * 2 + 1, dilate * 2 + 1), np.uint8)
    rmask = np.zeros((T, H, W), np.float32)
    for t in range(T):
        u = used[t].any(0).astype(np.uint8)
        if u.any():
            u = cv2.dilate(u, k)
            rmask[t] = cv2.GaussianBlur(u.astype(np.float32), (9, 9), 0).clip(0, 1)
            rmask[t][u > 0] = np.maximum(rmask[t][u > 0], 0.999)
    return rmask, used, active, st


def neighbor_rest_pose(i, masks, init, st, is_bad):
    """鏈上最近、沒壞、已停住的鄰居的停住遮罩，平移到骨牌 i 的位置（同一條鏈的骨牌倒法幾乎一樣）。"""
    c = lambda m: np.argwhere(m).mean(0)
    ci = c(init[i])
    best, bd = None, 1e9
    for j in range(masks.shape[1]):
        if j == i or is_bad[j] or st["settle"][j] < 0 or init[j].sum() < 10:
            continue
        d = np.linalg.norm(c(init[j]) - ci)
        if d < bd:
            best, bd = j, d
    if best is None:
        return None
    src = masks[st["settle"][best], best].astype(np.uint8)
    dy, dx = ci - c(init[best])
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(src, M, (src.shape[1], src.shape[0]), flags=cv2.INTER_NEAREST) > 0


def last_good(masks, st, init, t, i):
    for tt in range(t, -1, -1):
        if not (st["lost"][tt, i] or st["deformed"][tt, i]) and masks[tt, i].sum() >= 10:
            return masks[tt, i]
    return init[i]


def rest_poses(masks, st, init):
    """靜止姿態（物理先驗）：骨牌倒下後第一次停住的遮罩（evaluate.settle_times）；
    之後它不該再變形或移動。回傳 {i: (t_rest, mask)}。"""
    out = {}
    for i, t_rest in enumerate(st["settle"]):
        if t_rest >= 0:
            out[i] = (int(t_rest), last_good(masks, st, init, int(t_rest), i))
    return out


def pose_for_render(masks, used, active, st, init, t, i):
    """第 t 幀骨牌 i 用來渲染的遮罩：已靜止就用靜止姿態；變形/消失就用最後一個好的；否則用當幀。"""
    rest = st.get("rest", {})
    if USE_REST_POSE and i in rest and t >= rest[i][0]:
        return rest[i][1]
    m = masks[t, i]
    if st["lost"][t, i] or st["deformed"][t, i] or m.sum() < 10:
        return last_good(masks, st, init, t, i)
    return m


def paste_video(frames, masks, init, used, active, st, texes, rmask=None, clean_bg=True):
    """依姿態把正面貼圖畫回去。clean_bg：先把修復遮罩內的原像素（糊掉的殘影）用 inpaint 抹掉，
    再由遠到近（質心 y 小到大）畫骨牌，得到「乾淨桌面 + 剛體骨牌」的提示畫面。"""
    T = len(frames)
    out = []
    for t in range(T):
        f = frames[t]
        if clean_bg and rmask is not None and (rmask[t] > 0.5).any():
            f = cv2.inpaint(f, (rmask[t] > 0.5).astype(np.uint8), 5, cv2.INPAINT_TELEA)
        f = f.astype(np.float32)
        todo = []
        for i in range(masks.shape[1]):
            if not active[t, i]:
                continue
            m = pose_for_render(masks, used, active, st, init, t, i)
            if m.sum() < 5:
                continue
            todo.append((np.nonzero(m)[0].mean(), m, i))
        for _, m, i in sorted(todo, key=lambda x: x[0]):
            rgb, a = render_at(texes[i], m, f.shape)
            a = cv2.GaussianBlur(a, (3, 3), 0)[..., None]
            f = f * (1 - a) + rgb.astype(np.float32) * a
        out.append(f.clip(0, 255).astype(np.uint8))
    return out


# ---------------------------------------------------------------- 參考圖

def ref_sheet(textures, fallen_views=None, size=(832, 480), n=8):
    """參考圖：桌布顏色底，排上幾張正面骨牌（fixed）或倒下姿態的骨牌（pose）。"""
    W, H = size
    sheet = np.zeros((H, W, 3), np.uint8)
    sheet[:] = TABLE_RGB
    items = fallen_views if fallen_views is not None else textures
    # 選面積最大的幾張（離鏡頭近、細節多）
    items = sorted(items, key=lambda x: -x.shape[0] * x.shape[1])[:n]
    if not items:
        return sheet
    cols = min(len(items), 4)
    rows = int(np.ceil(len(items) / cols))
    cw, ch = W // cols, H // rows
    for k, it in enumerate(items):
        r, c = divmod(k, cols)
        s = min((cw - 20) / it.shape[1], (ch - 20) / it.shape[0])
        it2 = cv2.resize(it, (max(1, int(it.shape[1] * s)), max(1, int(it.shape[0] * s))), interpolation=cv2.INTER_CUBIC)
        y0 = r * ch + (ch - it2.shape[0]) // 2
        x0 = c * cw + (cw - it2.shape[1]) // 2
        sheet[y0:y0 + it2.shape[0], x0:x0 + it2.shape[1]] = it2
    return sheet


def fallen_view_crops(frames, masks, init, used, active, st, texes, T):
    """依倒下姿態渲染：把每張骨牌的正面貼圖變形到它終幀的姿態，再裁出來。"""
    crops = []
    t = T - 1
    for i in range(masks.shape[1]):
        if not active[t, i]:
            continue
        m = pose_for_render(masks, used, active, st, init, t, i)
        rgb, a = render_at(texes[i], m, frames[0].shape)
        ys, xs = np.nonzero(a > 0.5)
        if len(xs) < 20:
            continue
        crop = rgb[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
        am = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1, None]
        bg = np.empty_like(crop)
        bg[:] = TABLE_RGB
        crops.append((crop * am + bg * (1 - am)).astype(np.uint8))
    return crops


# ---------------------------------------------------------------- VACE

def load_vace(vram_limit):
    import torch
    from diffsynth.pipelines.wan_video_new import WanVideoPipeline, ModelConfig
    pipe = WanVideoPipeline.from_pretrained(
        torch_dtype=torch.bfloat16, device="cuda",
        model_configs=[
            ModelConfig(path=os.path.join(VACE_DIR, "diffusion_pytorch_model.safetensors"), offload_device="cpu"),
            ModelConfig(path=os.path.join(T2V_DIR, "models_t5_umt5-xxl-enc-bf16.pth"), offload_device="cpu"),
            ModelConfig(path=os.path.join(T2V_DIR, "Wan2.1_VAE.pth"), offload_device="cpu"),
        ],
        tokenizer_config=ModelConfig(path=os.path.join(T2V_DIR, "google", "umt5-xxl")),
        redirect_common_files=False,
    )
    pipe.enable_vram_management(vram_limit=vram_limit)
    return pipe


def run_vace(pipe, vace_frames, rmask, ref, prompt, seed, steps, input_frames=None, denoise=1.0, cfg=5.0):
    from PIL import Image
    to_pil = lambda a: Image.fromarray(a.astype(np.uint8))
    mask_pil = [Image.fromarray((np.repeat(m[..., None], 3, -1) > 0.5).astype(np.uint8) * 255) for m in rmask]
    kw = {}
    if input_frames is not None and denoise < 1.0:
        kw = dict(input_video=[to_pil(f) for f in input_frames], denoising_strength=denoise)
    video = pipe(
        prompt=prompt, negative_prompt=NEG_PROMPT,
        vace_video=[to_pil(f) for f in vace_frames], vace_video_mask=mask_pil,
        vace_reference_image=to_pil(ref) if ref is not None else None,
        seed=seed, tiled=True, num_inference_steps=steps, cfg_scale=cfg,
        height=vace_frames[0].shape[0], width=vace_frames[0].shape[1], num_frames=len(vace_frames), **kw)
    return [np.asarray(v)[..., :3] for v in video]


def composite(orig, gen, rmask):
    out = []
    for o, g, m in zip(orig, gen, rmask):
        m = m[..., None]
        out.append((g.astype(np.float32) * m + o.astype(np.float32) * (1 - m)).clip(0, 255).astype(np.uint8))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--method", required=True, choices=["fixed_ref", "pose_ref", "pose_hint", "paste", "paste_vace", "inpaint_only"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--denoise", type=float, default=0.6, help="paste_vace 的 denoising_strength")
    ap.add_argument("--vram_limit", type=float, default=10.0)
    ap.add_argument("--save_debug", action="store_true")
    ap.add_argument("--no_rest_pose", action="store_true", help="消融：不用靜止姿態先驗")
    ap.add_argument("--no_clean_bg", action="store_true", help="消融：貼圖前不先抹掉遮罩內的殘影")
    ap.add_argument("--tex_video", default=None,
                    help="子題 2 M2：外觀參考（正面貼圖）改從這支影片的第 0 幀取（第一回合原始起始圖），"
                         "而不是從要修的影片第 0 幀取（已經有第一回合的瑕疵）")
    ap.add_argument("--tex_tracks", default=None, help="和 --tex_video 對應的 tracks（同一組骨牌 ID）")
    ap.add_argument("--scope", default="bad", choices=["bad", "fallen"],
                    help="bad：只修壞掉的骨牌（最小介入，預設）；fallen：所有倒下的骨牌都重畫")
    ap.add_argument("--static_ids", type=int, nargs="*", default=[],
                    help="子題 2：已經倒下、應保持靜止的骨牌 ID（第 0 幀起就修、姿態固定為第 0 幀）")
    args = ap.parse_args()
    global USE_REST_POSE
    USE_REST_POSE = not args.no_rest_pose

    t0 = time.time()
    frames, fps = read_video(args.video)
    masks, init = load_tracks(args.tracks)
    T = min(len(frames), masks.shape[0])
    T = ((T - 1) // 4) * 4 + 1  # Wan 需要 4k+1 幀
    frames, masks = frames[:T], masks[:T]

    rmask, used, active, st = build_repair_masks(masks, init, static_ids=args.static_ids, scope=args.scope)
    if args.tex_video:
        tframes, _ = read_video(args.tex_video)
        _, tinit = load_tracks(args.tex_tracks)
        texes = build_textures(tframes[0], tinit)
        own = build_textures(frames[0], init)
        texes = [t if t is not None else o for t, o in zip(texes, own)]
    else:
        texes = build_textures(frames[0], init)
    texes = [t if t is not None else np.full((80, 40, 3), 200, np.uint8) for t in texes]
    pasted = paste_video(frames, masks, init, used, active, st, texes, rmask, clean_bg=not args.no_clean_bg)
    fixed = ref_sheet(texes)
    posed = ref_sheet(None, fallen_view_crops(frames, masks, init, used, active, st, texes, T))

    base = os.path.splitext(args.out)[0]
    if args.save_debug:
        cv2.imwrite(base + "_ref_fixed.png", cv2.cvtColor(fixed, cv2.COLOR_RGB2BGR))
        cv2.imwrite(base + "_ref_pose.png", cv2.cvtColor(posed, cv2.COLOR_RGB2BGR))
        write_video(base + "_mask.mp4", [(np.repeat(m[..., None], 3, -1) * 255).astype(np.uint8) for m in rmask], fps)

    if args.method == "paste":
        gen = pasted
    else:
        pipe = load_vace(args.vram_limit)
        gray = []
        for f, m in zip(frames, rmask):
            g = f.copy()
            g[m > 0.5] = 127
            gray.append(g)
        if args.method == "inpaint_only":      # 無參考的純 inpaint（消融）
            gen = run_vace(pipe, gray, rmask, None, args.prompt, args.seed, args.steps)
        elif args.method == "fixed_ref":
            gen = run_vace(pipe, frames, rmask, fixed, args.prompt, args.seed, args.steps)
        elif args.method == "pose_ref":
            gen = run_vace(pipe, frames, rmask, posed, args.prompt, args.seed, args.steps)
        elif args.method == "pose_hint":
            gen = run_vace(pipe, pasted, rmask, posed, args.prompt, args.seed, args.steps)
        elif args.method == "paste_vace":
            gen = run_vace(pipe, pasted, rmask, posed, args.prompt, args.seed, args.steps,
                           input_frames=pasted, denoise=args.denoise)
    out = composite(frames, gen, rmask)
    write_video(args.out, out, fps)
    if args.save_debug and args.method != "paste":
        write_video(base + "_raw.mp4", gen, fps)
    meta = dict(method=args.method, scope=args.scope, rest_pose=USE_REST_POSE, clean_bg=not args.no_clean_bg, tex_video=args.tex_video, video=os.path.basename(args.video), seed=args.seed, steps=args.steps,
                denoise=args.denoise, prompt=args.prompt, sec=round(time.time() - t0, 1),
                n_active=int(active[-1].sum()), mask_frac=float(rmask.mean()))
    with open(base + ".json", "w") as f:
        json.dump(meta, f, indent=1)
    print("[repair]", json.dumps(meta))


if __name__ == "__main__":
    main()
