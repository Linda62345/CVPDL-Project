"""多回合互動的物體記憶（全自動，不需 GPU）。

第一層：整段互動裡從來沒動過的區域，下一回合開始前用「記憶」（第一回合的原圖）蓋回去，
讓沒被碰到的東西不會隨回合數累積誤差。哪裡動過完全由影片本身決定，沒有人工遮罩。

  python memory.py step --memory orig.png --video turn_k.mp4 --out next_start.png --dirty_out dirty_k.png [--dirty dirty_k-1.png]

  --memory     第一回合的起始圖（記憶）
  --video      剛生成完的這一回合影片
  --dirty      到上一回合為止「動過的區域」（第一回合不用給）
  --out        下一回合的起始圖
  --dirty_out  更新後的「動過的區域」
固定設定（所有場景相同）：THR、GROW、FEATHER。

第二層（--extras extras.npz --tracks tracks.npz）：把 extras_track.py 找到的「清單外的東西」從下一回合起始圖移除。
  - 那塊地方在原圖裡不是任何「會動的物體」→ 直接用原圖的像素補（原圖就是那裡本來的樣子）。
  - 那塊地方原本有一個後來移走的物體 → 原圖會把物體畫回來，改用周圍像素修補（OpenCV Telea inpainting）。
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video  # noqa: E402

THR = 14       # 灰階差超過這個值算「動過」
GROW = 12      # 動過的區域往外擴的像素（留邊界、陰影）
FEATHER = 6    # 貼回時邊緣的漸層寬度
THR_OBJ = 40   # --clean：和原圖的色差超過這個值，才算「現在有物體在這裡」
MIN_OBJ = 60   # --clean：小於這個面積的碎塊不算物體
HARMONIZE = 40 # 色彩校正的平滑尺度（像素）；用 --harmonize 開啟（預設關，讓第一／二層的對照只差一個因素）


def moved_mask(frames):
    """這支影片裡，任何一幀和第 0 幀差異超過門檻的像素。"""
    g = np.stack([cv2.GaussianBlur(cv2.cvtColor(np.asarray(f), cv2.COLOR_RGB2GRAY), (5, 5), 0) for f in frames]).astype(np.int16)
    m = (np.abs(g - g[0]).max(0) > THR).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1, 2 * GROW + 1)))


def harmonize(last, memory, d, on=True):
    """生成區域的低頻色偏校正：在沒動的區域量「原圖 − 生成」，平滑後外插到動過的區域。
    只修整體的亮度／色調漂移，不動細節（物體的形狀和紋理還是生成的）。"""
    if not on or HARMONIZE <= 0:
        return last
    ref = (1 - d).astype(np.float32)
    k = (0, 0)
    w = cv2.GaussianBlur(ref, k, HARMONIZE)
    off = cv2.GaussianBlur((memory - last) * ref[..., None], k, HARMONIZE) / np.maximum(w, 1e-3)[..., None]
    a = np.clip(w / 0.05, 0, 1)[..., None]        # 離沒動的區域太遠的地方，沒有可靠的參考，就不校正
    return np.clip(last + a * off, 0, 255)


def _blobs(m):
    """去掉碎塊、往外擴 GROW。"""
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < MIN_OBJ:
            m[lab == i] = 0
    return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1, 2 * GROW + 1)))


def _diff(a, b):
    g = lambda x: cv2.GaussianBlur(x.astype(np.float32), (0, 0), 2)
    return np.abs(g(a) - g(b)).max(-1)


def step_clean(memory, frames, dirty=None):
    """--clean：只保留「現在有物體」的位置，其餘都還原成背景。
    1. 動過、而且現在和原圖明顯不同的地方 = 候選區（物體移進來了，或原本的物體離開了）。其餘動過的地方換回原圖。
    2. 候選區先用周圍的像素補成「沒有物體的背景」，再和生成的畫面比：差很多的才是物體，保留生成結果；
       差不多的是物體離開後留下的空地（常帶著殘影），用補出來的背景。"""
    mem = memory.astype(np.float32)
    last = np.asarray(frames[-1]).astype(np.float32)
    d = moved_mask(frames)
    if dirty is not None:
        d = np.maximum(d, (dirty > 127).astype(np.uint8))
    cand = d & _blobs(_diff(harmonize(last, mem, d), mem) > THR_OBJ)
    lh = harmonize(last, mem, cand)
    base = np.where(cand[..., None] > 0, lh, mem).round().astype(np.uint8)
    bg = cv2.inpaint(base, cand, 5, cv2.INPAINT_TELEA) if cand.any() else base
    obj = cand & _blobs(_diff(lh, bg) > THR_OBJ)
    a = cv2.GaussianBlur(obj.astype(np.float32), (2 * FEATHER + 1, 2 * FEATHER + 1), 0)
    a = np.maximum(a, obj)[..., None]
    out = a * lh + (1 - a) * bg.astype(np.float32)
    return out.round().astype(np.uint8), cand * 255, obj * 255


def step(memory, frames, dirty=None, harm=False):
    """回傳 (下一回合起始圖, 更新後的動過區域)。"""
    d = moved_mask(frames)
    if dirty is not None:
        d = np.maximum(d, (dirty > 127).astype(np.uint8))
    last = harmonize(np.asarray(frames[-1]).astype(np.float32), memory.astype(np.float32), d, harm)
    a = cv2.GaussianBlur(d.astype(np.float32), (2 * FEATHER + 1, 2 * FEATHER + 1), 0)
    a = np.maximum(a, d)[..., None]                      # 動過的地方一定用生成結果，漸層只往外
    out = a * last + (1 - a) * memory.astype(np.float32)
    return out.round().astype(np.uint8), d * 255


EXTRA_PAD = 6


def remove_extras(img, memory, extras, moved0):
    """img: 下一回合起始圖；extras: (K,H,W) 清單外的東西；moved0: 會動的物體在原圖的位置。"""
    if not len(extras):
        return img, 0
    pad = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * EXTRA_PAD + 1, 2 * EXTRA_PAD + 1))
    ex = cv2.dilate(extras.any(0).astype(np.uint8), pad) > 0
    from_mem = ex & ~moved0
    out = img.copy()
    out[from_mem] = memory[from_mem]
    rest = (ex & moved0).astype(np.uint8)
    if rest.any():
        out = cv2.inpaint(out, rest, 5, cv2.INPAINT_TELEA)
    return out, int(ex.sum())


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("step")
    for k in ("memory", "video", "out", "dirty_out"):
        s.add_argument("--" + k, required=True)
    s.add_argument("--dirty")
    s.add_argument("--harmonize", action="store_true", help="生成區域做低頻色彩校正，消除貼回原圖的接縫")
    s.add_argument("--clean", action="store_true", help="物體已經離開的地方也換回原圖（只保留現在有物體的位置）")
    s.add_argument("--extras", help="第二層：extras_track.py 輸出的這一回合 turn<k>_extras.npz")
    s.add_argument("--tracks", help="第二層：track_memory.py 的輸出（用來知道哪些物體原本在哪裡）")
    a = ap.parse_args()
    mem = cv2.cvtColor(cv2.imread(a.memory), cv2.COLOR_BGR2RGB)
    frames = read_video(a.video)[0]
    h, w = np.asarray(frames[0]).shape[:2]
    mem = cv2.resize(mem, (w, h), interpolation=cv2.INTER_AREA) if mem.shape[:2] != (h, w) else mem
    dirty = cv2.imread(a.dirty, 0) if a.dirty else None
    if a.clean:
        out, d, obj = step_clean(mem, frames, dirty)
        cv2.imwrite(a.dirty_out.replace('.png', '_obj.png'), obj)
    else:
        out, d = step(mem, frames, dirty, a.harmonize)
    if a.extras:
        z = np.load(a.tracks)
        T, N, H, W = z["shape"]
        m0 = np.unpackbits(z["masks"][0], axis=-1)[..., :W].astype(bool).reshape(N, H, W)
        out, k = remove_extras(out, mem, np.load(a.extras)["masks"], m0.any(0) if N else np.zeros((H, W), bool))
        print(f"[memory] layer 2: removed {k} px of things not in memory")
    cv2.imwrite(a.out, cv2.cvtColor(out, cv2.COLOR_RGB2BGR))
    cv2.imwrite(a.dirty_out, d)
    print(f"[memory] kept {100 - d.mean() / 2.55:.1f}% of the frame from memory -> {a.out}")


if __name__ == "__main__":
    main()
