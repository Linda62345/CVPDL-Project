"""用 ViewForce 的 3D 模型（scene_XX.glb）重新輸出影片：無頭 Chromium（Playwright，CPU 的 SwiftShader WebGL）
跑 viewer/ 的檢視器，逐幀指定相機和球路幀數、截圖，再合成 mp4。不需要 GPU。

輸出 glb/：
  <id>_orbit_play.mp4        邊播邊轉（球路放慢 3 倍）
  <id>_orbit_then_play.mp4   先靜止繞一圈（12 秒），再從原照片方向放慢 2 倍播放
  <id>_multiview.mp4         2×2：原 Goal Force 影片 / 原照片相機（同裁切）/ 俯視 / 側面
相機和 render_orbit.py、render_multiview.py 完全相同（同一套函式），只是改用他們的 3D 模型來畫。
執行：twoGoal/twoGoalView/.venv/bin/python render_glb.py [id ...]（需先在 viewer/ 開 http.server 8876）
"""
import base64, json, os, sys
import cv2
import imageio.v2 as imageio
import numpy as np
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_multiview as rm  # noqa: E402
import render_orbit as ro      # noqa: E402

URL = "http://127.0.0.1:8876/index.html"
OUT = os.path.join(HERE, os.environ.get("GLB_OUT", "glb"))


def shot(pg, cam, frame, w, h, trails, up=None, view_offset=None, fov=None):
    up = (-cam.R[1]).tolist() if up is None else up
    fov = fov if fov is not None else float(np.degrees(2 * np.arctan(h / 2 / cam.f)))
    o = dict(eye=cam.eye.tolist(), target=(cam.eye + cam.R[2]).tolist(), up=up, fov=fov, frame=int(frame),
             width=w, height=h, trails=trails, viewOffset=view_offset)
    url = pg.evaluate("o => window.scenePreview.snap(o)", o)
    img = cv2.imdecode(np.frombuffer(base64.b64decode(url.split(",", 1)[1]), np.uint8), cv2.IMREAD_COLOR)
    return cv2.resize(img, (w, h)) if img.shape[:2] != (h, w) else img


def label(img, text):
    cv2.rectangle(img, (0, 0), (img.shape[1], 26), (20, 20, 20), -1)
    cv2.putText(img, text, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (235, 235, 235), 1, cv2.LINE_AA)
    return img


def tag(img, d):
    """版本標籤（左上角，banner 下方）：修正版綠色、忠實版橘色。"""
    vl = d.get("version_label")
    if not vl: return img
    col = (60, 170, 60) if d.get("version") == "fixed" else (0, 130, 230)
    (tw, th), _ = cv2.getTextSize(vl, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
    cv2.rectangle(img, (6, 32), (16 + tw, 40 + th), col, -1)
    cv2.putText(img, vl, (11, 36 + th), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def annotate(img, cam, d, frame):
    """忠實版：被撞球開始動的那一刻，撞球和被撞球其實還沒碰到 → 畫出兩顆球當時的位置和間距。"""
    if d.get("version") != "raw": return img
    T = d["tracks"]; ix = [d["ball_nodes"].index(n) for n in d["cab_nodes"]]
    for e in d.get("events", []):
        t0 = e["s"]
        if not e["fake"] or not (t0 - 2 <= frame <= t0 + 25): continue
        P = np.array([T[t0][ix[e["h"]]], T[t0][ix[e["x"]]]]); Pc = cam.cam(P)
        if (Pc[:, 2] <= 0.05).any(): continue
        uv = cam.proj_cam(Pc).astype(int)
        col = (255, 0, 255)
        for q in uv: cv2.circle(img, tuple(q), 14, col, 2, cv2.LINE_AA)
        cv2.line(img, tuple(uv[0]), tuple(uv[1]), col, 2, cv2.LINE_AA)
        txt = f"{e['hitter']}-{e['target']}: {e['target']} starts moving, but no contact (gap {e['gap_r']:.1f} ball radii)"
        org = (int(np.clip(uv.mean(0)[0] - 220, 6, img.shape[1] - 470)), int(np.clip(uv.min(0)[1] - 26, 50, img.shape[0] - 10)))
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(img, (org[0] - 4, org[1] - th - 6), (org[0] + tw + 4, org[1] + 6), (40, 0, 40), -1)
        cv2.putText(img, txt, org, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 200, 255), 1, cv2.LINE_AA)
    return img


def writer(path, fps):
    return imageio.get_writer(path, fps=fps, codec="libx264", quality=8, macro_block_size=16, ffmpeg_params=["-movflags", "+faststart"])


def render(pg, rid):
    pg.evaluate("id => window.scenePreview.load(id)", rid)
    pg.wait_for_function("id => window.scenePreview.data && window.scenePreview.data.scene === id", arg=rid, timeout=120000)
    d = json.load(open(os.path.join(HERE, "viewer/models", f"{rid}.json")))
    scene = [r for r in json.load(open(os.path.join(HERE, "viewer/models/replays.json"))) if r["id"] == rid][0]["scene"]
    n = len(d["tracks"]); fps = d["fps"]
    vc = cv2.VideoCapture(os.path.join(HERE, "viewer/videos", f"{rid}.mp4")); gfs = []
    while True:
        ok, g = vc.read()
        if not ok: break
        gfs.append(g)
    gf_at = lambda i: gfs[min(i, len(gfs) - 1)]

    # ---- 環繞（1280×720）----
    W, H = ro.W, ro.H; rm.PW, rm.PH = W, H; f = ro.fixed_zoom(d)
    wr = writer(os.path.join(OUT, f"{rid}_orbit_play.mp4"), fps); slow = 3; N = n * slow
    for t in range(N):
        i = t // slow; az = 360.0 * t / (N - 1)
        oc = ro.orbit_cam(d, az, f); img = annotate(shot(pg, oc, i, W, H, True), oc, d, i); tag(img, d)
        label(img, f"{rid}   3D orbit while playing (3x slow)   view {az:5.1f} deg from photo direction   frame {i}/{n - 1}")
        wr.append_data(ro.pip(img, gf_at(i), "original Goal Force video")[:, :, ::-1])
        if t == N // 3: cv2.imwrite(os.path.join(OUT, f"{rid}_orbit_play_sample.jpg"), img)
    wr.close()
    wr = writer(os.path.join(OUT, f"{rid}_orbit_then_play.mp4"), fps); M = int(12 * fps)
    for t in range(M):
        az = 360.0 * t / (M - 1)
        img = tag(shot(pg, ro.orbit_cam(d, az, f), 0, W, H, False), d)
        label(img, f"{rid}   part 1: orbit the scene (balls still)   view {az:5.1f} deg from photo direction")
        wr.append_data(ro.pip(img, gf_at(0), "original Goal Force video (frame 0)")[:, :, ::-1])
    cam0 = ro.orbit_cam(d, 0.0, f)
    for t in range(n * 2):
        i = t // 2; img = tag(annotate(shot(pg, cam0, i, W, H, True), cam0, d, i), d)
        label(img, f"{rid}   part 2: play (2x slow) from photo direction   frame {i}/{n - 1}")
        wr.append_data(ro.pip(img, gf_at(i), "original Goal Force video")[:, :, ::-1])
    wr.close()

    # ---- 2×2 多視角（每格 832×480）----
    PW, PH = 832, 480; rm.PW, rm.PH = PW, PH
    summ = {x["scene"]: x for x in json.load(open(os.path.join(rm.PROJ, "twoGoal/experiments/01_baseline/scenes_summary.json")))}
    box = summ[scene]["crop_box"]; pc = d["photo_camera"]; Wp, Hp = pc["size"]; s = PW / (box[2] - box[0])
    cam_pv, cam_top, cam_side = rm.cameras(d, box)
    cam_photo = rm.Cam(pc["eye"], pc["R"], pc["f"], 0, 0)
    # 原照片相機 + 和影片一樣的裁切：three.js 的 setViewOffset(全圖寬, 全圖高, 左上 x, 左上 y, 寬, 高)
    vo = [Wp * s, Hp * s, box[0] * s, box[1] * s, PW, PH]
    fov_photo = float(np.degrees(2 * np.arctan(Hp / 2 / pc["f"])))
    wr = writer(os.path.join(OUT, f"{rid}_multiview.mp4"), fps)
    for i in range(n):
        gf = tag(label(cv2.resize(gf_at(i), (PW, PH)), f"{rid}  original Goal Force video   frame {i}/{n - 1}"), d)
        p1 = label(annotate(shot(pg, cam_photo, i, PW, PH, False, view_offset=vo, fov=fov_photo), cam_pv, d, i), "3D replay (ViewForce model) - source photo camera, same crop")
        p2 = label(annotate(shot(pg, cam_top, i, PW, PH, True), cam_top, d, i), "3D replay - top view (photo camera side = bottom)")
        p3 = label(annotate(shot(pg, cam_side, i, PW, PH, True), cam_side, d, i), "3D replay - side view (+90 deg around table)")
        frame = np.vstack([np.hstack([gf, p1]), np.hstack([p2, p3])])
        cv2.line(frame, (PW, 0), (PW, 2 * PH), (90, 90, 90), 2); cv2.line(frame, (0, PH), (2 * PW, PH), (90, 90, 90), 2)
        wr.append_data(frame[:, :, ::-1])
        if i == 40: cv2.imwrite(os.path.join(OUT, f"{rid}_multiview_frame040.jpg"), frame)
    wr.close()
    print(rid, "done", flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    ids = sys.argv[1:] or [r["id"] for r in json.load(open(os.path.join(HERE, "viewer/models/replays.json")))]
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        pg = b.new_page(viewport={"width": 1400, "height": 900})
        pg.goto(URL)
        pg.wait_for_function("window.scenePreview && window.scenePreview.data", timeout=120000)
        pg.add_style_tag(content="nav{display:none!important} #gf{display:none!important}")
        pg.evaluate("window.__offline = true")
        for rid in ids: render(pg, rid)
        b.close()


if __name__ == "__main__":
    main()
