"""把 3D 重播畫成 2×2 多視角 mp4（只用 CPU，不需要瀏覽器 / GPU）。

左上：原本的 Goal Force 影片（twoGoal 實驗 17）
右上：3D 重播，從反推的原照片相機看
左下：俯視（照片相機那一側在下方）
右下：繞到側面（照片相機繞桌子中心轉 90°）

3D 是簡單模型：桌布 / 桌框顏色從原照片取樣，球是有明暗的圓球，陰影是桌面上的橢圓。
輸入：viewer/models/<id>.json（build_replay.py 產生）、viewer/videos/<id>.mp4、原照片。
輸出：multiview/<id>_multiview.mp4（H.264）、multiview/<id>_frame040.jpg
"""
import json, os, sys
import cv2
import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, "../../../.."))
PW, PH = 832, 480                                  # 每格大小（= Goal Force 影片）
LABEL = "CAB"
LCOL = [(255, 255, 255), (80, 80, 255), (0, 220, 255)]     # BGR：C 白、A 紅、B 黃


# ---------------- 相機 ----------------
class Cam:
    """OpenCV 相機：R 的列 = 相機 x（右）、y（下）、z（前）在世界座標的方向。"""
    def __init__(self, eye, R, f, cx, cy):
        self.eye, self.R, self.f, self.cx, self.cy = np.asarray(eye, float), np.asarray(R, float), f, cx, cy

    def cam(self, P):
        return (np.asarray(P, float) - self.eye) @ self.R.T

    def proj_cam(self, Pc):
        return Pc[:, :2] / Pc[:, 2:3] * self.f + [self.cx, self.cy]


def look_at(eye, target, f, down_hint=None):
    eye = np.asarray(eye, float); z = np.asarray(target, float) - eye; z /= np.linalg.norm(z)
    if down_hint is None:
        x = np.cross(z, [0, 1, 0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    else:
        y = np.asarray(down_hint, float); y = y - y.dot(z) * z; y /= np.linalg.norm(y); x = np.cross(y, z)
    return Cam(eye, np.stack([x, y, z]), f, PW / 2, PH / 2)


def clip_near(Pc, near=0.02):
    """多邊形對近平面裁切（Sutherland–Hodgman）。"""
    out = []
    for i in range(len(Pc)):
        a, b = Pc[i], Pc[(i + 1) % len(Pc)]
        ia, ib = a[2] > near, b[2] > near
        if ia: out.append(a)
        if ia != ib:
            t = (near - a[2]) / (b[2] - a[2]); out.append(a + t * (b - a))
    return np.array(out)


def poly(img, cam, P, color):
    Pc = clip_near(cam.cam(P))
    if len(Pc) >= 3:
        cv2.fillPoly(img, [np.int32(np.round(cam.proj_cam(Pc) * 4))], color, cv2.LINE_AA, shift=2)


# ---------------- 顏色取樣 ----------------
def photo_of(scene):
    sys.path.insert(0, os.path.join(PROJ, "twoGoal/twoGoalView/runs/vf_scenes"))
    from fit_camera import load_scenes, photo
    sc = [s for s in load_scenes() if s["name"] == scene][0]
    return photo(sc["photo"])


def sample_colors(d, rgb):
    pc = d["photo_camera"]; h, w = rgb.shape[:2]
    cam = Cam(pc["eye"], pc["R"], pc["f"], w / 2, h / 2)
    P0 = np.array(d["tracks"][0]); rad = np.array(d["radii"])
    Pc = cam.cam(P0); uv = cam.proj_cam(Pc); rp = rad / Pc[:, 2] * pc["f"]
    balls = []
    for (u, v), r in zip(uv, rp):
        if 0 <= u < w and 0 <= v < h and r > 1:
            yy, xx = np.ogrid[:h, :w]; m = (xx - u) ** 2 + (yy - v) ** 2 < (0.55 * r) ** 2
            px = rgb[m]; px = px[px.max(1) < 250] if (px.max(1) < 250).sum() > 5 else px   # 去掉反光
            balls.append(np.median(px, 0))
        else:
            balls.append(np.array([200, 200, 200]))
    # 桌布：桌面上格點投影到照片、離球遠的地方取中位數
    c, (sx, sz) = np.array(d["center"]), d["span"]
    g = np.array([[c[0] + a * sx, 0, c[2] + b * sz] for a in np.linspace(-.45, .45, 15) for b in np.linspace(-.45, .45, 15)])
    gc = cam.cam(g); ok = gc[:, 2] > 0; q = cam.proj_cam(gc[ok])
    q = q[(q[:, 0] >= 0) & (q[:, 0] < w) & (q[:, 1] >= 0) & (q[:, 1] < h)]
    far = [p for p in q if np.min(np.linalg.norm(uv - p, axis=1) - 2 * rp) > 0]
    cloth = np.median([rgb[int(v), int(u)] for u, v in far], 0) if far else np.array([40, 120, 90])
    return [b[::-1].astype(int).tolist() for b in balls], cloth[::-1].astype(int).tolist()   # → BGR


# ---------------- 畫一格 ----------------
def draw_scene(cam, d, pos, colors, cloth, trails=None, title="", idx_cab=()):
    img = np.zeros((PH, PW, 3), np.uint8); img[:] = (34, 30, 27)
    c, (sx, sz) = np.array(d["center"]), d["span"]; rad = np.array(d["radii"]); rm = float(np.median(rad))
    rail_w, rail_h = 0.06 * max(sx, sz), 1.4 * rm
    rect = lambda e, y: np.array([[c[0] - sx / 2 - e, y, c[2] - sz / 2 - e], [c[0] + sx / 2 + e, y, c[2] - sz / 2 - e],
                                  [c[0] + sx / 2 + e, y, c[2] + sz / 2 + e], [c[0] - sx / 2 - e, y, c[2] + sz / 2 + e]])
    poly(img, cam, rect(rail_w, rail_h), (32, 52, 84))           # 桌框（木頭色）
    poly(img, cam, rect(0, rail_h * 0.6), tuple(int(x * 0.8) for x in cloth))   # 庫邊
    poly(img, cam, rect(0, 0), tuple(cloth))                     # 桌布
    if trails is not None:                                       # 球路（只畫 C、A、B）
        for k, tr in enumerate(trails):
            Pc = cam.cam(np.c_[tr[:, 0], np.full(len(tr), 0.002), tr[:, 2]])
            if len(tr) > 1 and (Pc[:, 2] > 0.02).all():
                cv2.polylines(img, [np.int32(np.round(cam.proj_cam(Pc) * 4))], False, LCOL[k], 2, cv2.LINE_AA, shift=2)
    # 陰影
    for p, r in zip(pos, rad):
        ang = np.linspace(0, 2 * np.pi, 24)
        ring = np.c_[p[0] + 1.1 * r * np.cos(ang) + 0.3 * r, np.full(24, 0.001), p[2] + 1.1 * r * np.sin(ang) + 0.3 * r]
        Pc = cam.cam(ring)
        if (Pc[:, 2] > 0.02).all():
            sh = img.copy(); cv2.fillPoly(sh, [np.int32(cam.proj_cam(Pc))], (0, 0, 0), cv2.LINE_AA)
            img = cv2.addWeighted(sh, 0.35, img, 0.65, 0)
    # 球：遠的先畫
    Pc = cam.cam(pos); order = np.argsort(-Pc[:, 2])
    for i in order:
        if Pc[i, 2] <= 0.02: continue
        u, v = cam.proj_cam(Pc[i:i + 1])[0]; r = rad[i] / Pc[i, 2] * cam.f
        if r < 0.8 or not (-r < u < PW + r and -r < v < PH + r): continue
        col = np.array(colors[i], float); ci = (int(round(u * 4)), int(round(v * 4)))
        cv2.circle(img, ci, int(round(r * 4)), tuple(int(x) for x in col * 0.55), -1, cv2.LINE_AA, shift=2)
        cv2.circle(img, (int(round((u - r * .08) * 4)), int(round((v - r * .08) * 4))), int(round(r * .88 * 4)),
                   tuple(int(x) for x in col), -1, cv2.LINE_AA, shift=2)
        hl = np.minimum(col * 0.4 + 160, 255)
        cv2.circle(img, (int(round((u - r * .35) * 4)), int(round((v - r * .4) * 4))), max(1, int(round(r * .22 * 4))),
                   tuple(int(x) for x in hl), -1, cv2.LINE_AA, shift=2)
        if i in idx_cab:
            k = list(idx_cab).index(i)
            cv2.putText(img, LABEL[k], (int(u + r + 3), int(v - r)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(img, LABEL[k], (int(u + r + 3), int(v - r)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, LCOL[k], 1, cv2.LINE_AA)
    banner(img, title)
    return img


def banner(img, text):
    cv2.rectangle(img, (0, 0), (PW, 26), (20, 20, 20), -1)
    cv2.putText(img, text, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (235, 235, 235), 1, cv2.LINE_AA)


def fit_zoom(cam, d, margin=0.9):
    """調整焦距，讓整張桌子（含桌框）剛好填滿畫面。"""
    c, (sx, sz) = np.array(d["center"]), d["span"]; e = 0.06 * max(sx, sz)
    P = np.array([[c[0] + a * (sx / 2 + e), 0, c[2] + b * (sz / 2 + e)] for a in (-1, 1) for b in (-1, 1)])
    Pc = cam.cam(P); q = Pc[:, :2] / Pc[:, 2:3]
    cam.f = margin * min(PW / 2 / np.abs(q[:, 0]).max(), PH / 2 / np.abs(q[:, 1]).max())
    return cam


def cameras(d, crop_box):
    pc = d["photo_camera"]; W, H = pc["size"]; x0, y0, x1, _ = crop_box; s = PW / (x1 - x0)
    # 和 Goal Force 影片同一個裁切：影片像素 = (照片像素 − 裁切左上角) × s
    photo = Cam(pc["eye"], pc["R"], pc["f"] * s, (W / 2 - x0) * s, (H / 2 - y0) * s)
    c = np.array(d["center"]); sx, sz = d["span"]; diag = np.hypot(sx, sz)
    toward = np.array(pc["eye"]) - c; toward[1] = 0; toward /= np.linalg.norm(toward)
    # 俯視：桌子長邊水平；照片相機那一側在下方
    long_x = sx >= sz
    down = np.array([0, 0, 1.0]) if long_x else np.array([1.0, 0, 0])
    if down.dot(toward) < 0: down = -down
    top = fit_zoom(look_at(c + [0, diag * 1.25, 0], c, 1.0, down_hint=down), d)
    off = np.array(pc["eye"]) - c; a = np.radians(90)
    rot = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    hd = np.hypot(off[0], off[2]); el = max(off[1], 0.5 * hd)
    side_off = rot @ np.array([off[0], 0, off[2]])
    side = fit_zoom(look_at(c + side_off + [0, el, 0], c, 1.0), d)
    return photo, top, side


def render(rid):
    d = json.load(open(os.path.join(HERE, "viewer/models", f"{rid}.json")))
    scene = [r for r in json.load(open(os.path.join(HERE, "viewer/models/replays.json"))) if r["id"] == rid][0]["scene"]
    colors, cloth = sample_colors(d, photo_of(scene))
    idx_cab = [d["ball_nodes"].index(n) for n in d["cab_nodes"]]
    T = np.array(d["tracks"]); n = len(T)
    summ = {x["scene"]: x for x in json.load(open(os.path.join(PROJ, "twoGoal/experiments/01_baseline/scenes_summary.json")))}
    cam_photo, cam_top, cam_side = cameras(d, summ[scene]["crop_box"])
    vc = cv2.VideoCapture(os.path.join(HERE, "viewer/videos", f"{rid}.mp4"))
    os.makedirs(os.path.join(HERE, "multiview"), exist_ok=True)
    out = os.path.join(HERE, "multiview", f"{rid}_multiview.mp4")
    wr = imageio.get_writer(out, fps=d["fps"], codec="libx264", quality=8, macro_block_size=16,
                            ffmpeg_params=["-movflags", "+faststart"])
    last = None
    for i in range(n):
        ok, gf = vc.read(); gf = cv2.resize(gf, (PW, PH)) if ok else last
        last = gf; gf = gf.copy(); banner(gf, f"{rid}  original Goal Force video   frame {i}/{n - 1}")
        trails = [T[:i + 1, j] for j in idx_cab]
        p1 = draw_scene(cam_photo, d, T[i], colors, cloth, None, "3D replay - source photo camera (same crop as the video)", idx_cab)
        p2 = draw_scene(cam_top, d, T[i], colors, cloth, trails, "3D replay - top view (photo camera side = bottom)", idx_cab)
        p3 = draw_scene(cam_side, d, T[i], colors, cloth, trails, "3D replay - side view (+90 deg around table)", idx_cab)
        frame = np.vstack([np.hstack([gf, p1]), np.hstack([p2, p3])])
        cv2.line(frame, (PW, 0), (PW, 2 * PH), (90, 90, 90), 2); cv2.line(frame, (0, PH), (2 * PW, PH), (90, 90, 90), 2)
        wr.append_data(frame[:, :, ::-1])
        if i == 40: cv2.imwrite(os.path.join(HERE, "multiview", f"{rid}_frame040.jpg"), frame)
    wr.close()
    print(rid, "->", out, flush=True)


if __name__ == "__main__":
    ids = sys.argv[1:] or [r["id"] for r in json.load(open(os.path.join(HERE, "viewer/models/replays.json")))]
    for rid in ids: render(rid)
