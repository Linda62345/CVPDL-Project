"""3D 環繞影片（只用 CPU）。每支 twoGoal 影片輸出兩種：

1. <id>_orbit_play.mp4：鏡頭一邊繞桌子一圈、一邊播放球路（球路放慢 3 倍，約 16 秒一圈）。
2. <id>_orbit_then_play.mp4：球先不動、鏡頭繞一圈（12 秒）→ 回到原照片方向，放慢 2 倍播放球路。

鏡頭從「原照片相機的方向」出發（同方位角、同仰角，但拉遠到看得到整張桌子）。
右下角小視窗：原本的 Goal Force 影片，和球路同步。
畫 3D 的函式沿用 render_multiview.py（同樣的桌子、球、陰影、球路）。
"""
import json, os, sys
import cv2
import imageio.v2 as imageio
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_multiview as rm  # noqa: E402

W, H = 1280, 720
rm.PW, rm.PH = W, H                                 # 讓 draw_scene / banner 用這個大小


def orbit_cam(d, az_deg, f=None):
    pc = d["photo_camera"]; c = np.array(d["center"]); sx, sz = d["span"]; diag = np.hypot(sx, sz)
    off = np.array(pc["eye"]) - c; hd = np.hypot(off[0], off[2])
    el = max(off[1], 0.45 * hd); rad = max(hd, 0.95 * diag)
    el = el / hd * rad                              # 保持原照片的仰角
    az = np.arctan2(off[2], off[0]) + np.radians(az_deg)
    eye = c + [rad * np.cos(az), el, rad * np.sin(az)]
    cam = rm.look_at(eye, c, 1.0)
    cam.cx, cam.cy = W / 2, H / 2
    if f is None: rm.fit_zoom(cam, d, margin=0.92)
    else: cam.f = f
    return cam


def fixed_zoom(d):
    """整圈用同一個焦距（取各角度裡最小的），轉的時候桌子大小不會忽大忽小。"""
    return min(orbit_cam(d, a).f for a in range(0, 360, 15))


def pip(frame, gf, label):
    if gf is None: return frame
    w = W // 3; h = int(w * gf.shape[0] / gf.shape[1]); small = cv2.resize(gf, (w, h))
    x0, y0 = W - w - 12, H - h - 12
    cv2.rectangle(frame, (x0 - 2, y0 - 22), (x0 + w + 2, y0 + h + 2), (20, 20, 20), -1)
    cv2.putText(frame, label, (x0 + 4, y0 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 235), 1, cv2.LINE_AA)
    frame[y0:y0 + h, x0:x0 + w] = small
    return frame


def writer(path, fps):
    return imageio.get_writer(path, fps=fps, codec="libx264", quality=8, macro_block_size=16, ffmpeg_params=["-movflags", "+faststart"])


def render(rid):
    d = json.load(open(os.path.join(HERE, "viewer/models", f"{rid}.json")))
    scene = [r for r in json.load(open(os.path.join(HERE, "viewer/models/replays.json"))) if r["id"] == rid][0]["scene"]
    colors, cloth = rm.sample_colors(d, rm.photo_of(scene))
    idx_cab = [d["ball_nodes"].index(n) for n in d["cab_nodes"]]
    T = np.array(d["tracks"]); n = len(T); fps = d["fps"]; f = fixed_zoom(d)
    vc = cv2.VideoCapture(os.path.join(HERE, "viewer/videos", f"{rid}.mp4")); gfs = []
    while True:
        ok, g = vc.read()
        if not ok: break
        gfs.append(g)
    gf_at = lambda i: gfs[min(i, len(gfs) - 1)] if gfs else None
    out_dir = os.path.join(HERE, "orbit"); os.makedirs(out_dir, exist_ok=True)

    # 1. 邊播邊轉：球路放慢 3 倍，鏡頭轉一圈
    slow = 3; N = n * slow; wr = writer(os.path.join(out_dir, f"{rid}_orbit_play.mp4"), fps)
    for t in range(N):
        i = t // slow; az = 360.0 * t / (N - 1)
        img = rm.draw_scene(orbit_cam(d, az, f), d, T[i], colors, cloth, [T[:i + 1, j] for j in idx_cab],
                            f"{rid}   3D orbit while playing (3x slow)   view {az:5.1f} deg from photo direction   frame {i}/{n - 1}", idx_cab)
        wr.append_data(pip(img, gf_at(i), "original Goal Force video")[:, :, ::-1])
        if t == N // 3: cv2.imwrite(os.path.join(out_dir, f"{rid}_orbit_play_sample.jpg"), img)
    wr.close()

    # 2. 先轉再播：靜止繞一圈（12 秒）→ 原照片方向放慢 2 倍播放
    wr = writer(os.path.join(out_dir, f"{rid}_orbit_then_play.mp4"), fps); M = int(12 * fps)
    for t in range(M):
        az = 360.0 * t / (M - 1)
        img = rm.draw_scene(orbit_cam(d, az, f), d, T[0], colors, cloth, None,
                            f"{rid}   part 1: orbit the scene (balls still)   view {az:5.1f} deg from photo direction", idx_cab)
        wr.append_data(pip(img, gf_at(0), "original Goal Force video (frame 0)")[:, :, ::-1])
    cam0 = orbit_cam(d, 0.0, f)
    for t in range(n * 2):
        i = t // 2
        img = rm.draw_scene(cam0, d, T[i], colors, cloth, [T[:i + 1, j] for j in idx_cab],
                            f"{rid}   part 2: play (2x slow) from photo direction   frame {i}/{n - 1}", idx_cab)
        wr.append_data(pip(img, gf_at(i), "original Goal Force video")[:, :, ::-1])
    wr.close()
    print(rid, "done", flush=True)


if __name__ == "__main__":
    ids = sys.argv[1:] or [r["id"] for r in json.load(open(os.path.join(HERE, "viewer/models/replays.json")))]
    for rid in ids: render(rid)
