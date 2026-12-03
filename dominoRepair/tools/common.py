"""共用工具：影片讀寫、骨牌顏色遮罩、點數（pip）偵測、清晰度。

只依賴 numpy / opencv / imageio，CPU 即可跑。
"""
import os
import cv2
import numpy as np
import imageio.v2 as imageio

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.dirname(HERE)            # dominoRepair/
REPO = os.path.dirname(TOPIC)            # CVPDL-Project/
GF = os.path.join(REPO, "goal-force")    # goal-force/（不進 git）

# 官方骨牌場景的米白色骨牌（HSV, OpenCV 範圍 H:0-180）
CREAM_LO = (12, 25, 120)
CREAM_HI = (38, 140, 255)


def read_video(path):
    """回傳 list of RGB uint8 frames 與 fps。"""
    r = imageio.get_reader(path)
    fps = r.get_meta_data().get("fps", 16)
    frames = [np.asarray(f)[..., :3] for f in r]
    r.close()
    return frames, fps


def write_video(path, frames, fps=16, quality=8):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    w = imageio.get_writer(path, fps=fps, codec="libx264", quality=quality, macro_block_size=1)
    for f in frames:
        w.append_data(np.asarray(f, dtype=np.uint8))
    w.close()


def cream_mask(rgb, roi=None):
    """米白色骨牌表面的像素遮罩（uint8 0/255）。roi: 只保留這個 bool 遮罩內的像素。"""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    m = cv2.inRange(hsv, CREAM_LO, CREAM_HI)
    if roi is not None:
        m[~roi] = 0
    return m


def domino_region(rgb, roi=None):
    """骨牌區域（把點數的洞補起來）。"""
    m = cream_mask(rgb, roi)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return m


def detect_pips(rgb, roi=None, min_area=3, max_area=160):
    """偵測骨牌上的黑點。回傳 (N,2) 的 (x,y) 中心。

    條件：在骨牌區域內、比周圍暗、面積小、接近圓形。骨牌糊掉或融化時點數會消失，
    所以點數是「骨牌外觀完整度」的代理指標。
    """
    region = domino_region(rgb, roi) > 0
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    local = cv2.blur(gray, (15, 15))
    dark = (gray < local - 35) & (gray < 110) & region
    dark = dark.astype(np.uint8)
    n, lab, stats, cent = cv2.connectedComponentsWithStats(dark, connectivity=8)
    pts = []
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a < min_area or a > max_area:
            continue
        if max(w, h) > 3 * max(1, min(w, h)):
            continue
        if a < 0.35 * w * h:
            continue
        pts.append(cent[i])
    return np.array(pts, dtype=np.float32).reshape(-1, 2)


def sharpness(rgb, mask):
    """遮罩內的 Laplacian 變異數（越大越清晰）。"""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    m = mask > 0
    if m.sum() < 50:
        return 0.0
    return float(lap[m].var())


def table_roi(shape, y_min=100):
    """忽略畫面上方的房間背景（沙發等），只看桌面附近。"""
    h, w = shape[:2]
    roi = np.zeros((h, w), bool)
    roi[y_min:, :] = True
    return roi


def save_tracks(path, masks, init_masks):
    np.savez_compressed(path, masks=np.packbits(masks, axis=-1), init_masks=np.packbits(init_masks, axis=-1),
                        shape=np.array(masks.shape))


def load_tracks(path):
    d = np.load(path)
    T, N, H, W = d["shape"]
    masks = np.unpackbits(d["masks"], axis=-1)[..., :W].astype(bool)
    init = np.unpackbits(d["init_masks"], axis=-1)[..., :W].astype(bool)
    return masks, init
