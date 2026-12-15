"""方法 2：用 ViewForce 模型裡的球心 3D 位置 ↔ 我們照片上人工標的 C、A、B 像素，反推原照片的相機。

- 3D：scene_XX.json 第 0 幀的球心（glTF，Y 軸向上，桌面 = XZ 平面）。
- 2D：twoGoal/experiments/01_baseline/make_inputs.py 的 SCENES（原始照片像素的 C、A、B、半徑 r）。
- 相機：位置先用 source_eye，求旋轉 + 焦距（主點 = 照片中心）；誤差大時位置也一起微調（加正則）。
- 球多的場景：C、A、B 對應哪顆球未知 → 所有排列都試；用「其他球投影後離照片上偵測到的圓多近」選最合理的。
輸出：camera_fit.json、overlay_<pool>.jpg、overlay_all.jpg。只用 CPU。
"""
import ast, itertools, json, os
import cv2
import numpy as np
from PIL import Image, ImageOps
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))           # CVPDL-Project
TG = os.path.join(ROOT, "twoGoal")
# scene_07（pool1）的黃球（我們的 C）被 ViewForce 為了展示往桌內移了約 0.32 m → 反推相機時不用它
WT = {}
# 依球的顏色固定 C、A、B 對應哪顆球；free_C = C 的桌面位置當未知數一起求
FIX = {"pool1": dict(nodes=["Ball_yellow", "Ball_red", "Ball_white"], free_C=True)}
MAP = {"pool8": "01", "pool7": "02", "pool6b": "03", "pool5": "04", "pool4": "05", "pool3": "06", "pool1": "07", "pool2": "08"}


def load_scenes():
    src = open(os.path.join(TG, "experiments/01_baseline/make_inputs.py")).read()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "SCENES":
            ns = {}; exec(compile(ast.Module([node], []), "scenes", "exec"), {"dict": dict}, ns); return ns["SCENES"]


def photo(n):
    d = os.path.join(TG, "data/photos"); f = [x for x in os.listdir(d) if x.endswith(f"_{n}.jpg")][0]
    return np.array(ImageOps.exif_transpose(Image.open(os.path.join(d, f))).convert("RGB"))


def rotvec_lookat(eye, target):
    """OpenCV 相機（x 右、y 下、z 前）看向 target，世界 Y 軸向上。"""
    z = target - eye; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 1, 0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); return cv2.Rodrigues(R)[0].ravel()


def project(params, P, eye0, cx, cy, free_eye):
    rv, logf = params[:3], params[3]
    eye = eye0 + (params[4:7] if free_eye else 0)
    R = cv2.Rodrigues(rv)[0]; Pc = (P - eye) @ R.T
    f = np.exp(logf); uv = Pc[:, :2] / Pc[:, 2:3] * f + [cx, cy]
    return uv, Pc[:, 2], f


def fit(P, uv, rad3, rad_px, eye0, center, w, h, free_eye=False, wt=None):
    wt = np.ones(len(P)) if wt is None else np.asarray(wt, float)
    cx, cy = w / 2, h / 2; best = None
    for ff in (0.6, 1.0, 1.6, 2.5):
        x0 = np.r_[rotvec_lookat(eye0, center), np.log(ff * max(w, h)), np.zeros(3) if free_eye else []]
        def res(x):
            q, z, f = project(x, P, eye0, cx, cy, free_eye)
            r = [((q - uv) * wt[:, None]).ravel(), 0.5 * wt * (rad3 / np.maximum(z, 1e-3) * f - rad_px), 50 * np.maximum(0.05 - z, 0)]
            if free_eye: r.append(20 * x[4:7] * max(w, h) / np.linalg.norm(eye0 - center))
            return np.concatenate(r)
        s = least_squares(res, x0, max_nfev=400)
        if best is None or s.cost < best.cost: best = s
    q, z, f = project(best.x, P, eye0, cx, cy, free_eye)
    return best.x, float((np.linalg.norm(q - uv, axis=1) * wt).sum() / wt.sum()), f


def circles(rgb, r):
    g = cv2.medianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), 5)
    c = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, dp=1.2, minDist=max(6, r * 1.2), param1=90, param2=18,
                         minRadius=max(3, int(r * 0.4)), maxRadius=int(r * 1.8))
    return np.zeros((0, 3)) if c is None else c[0]


def main():
    out = {}; tiles = []
    for sc in load_scenes():
        name = sc["name"]; vf = json.load(open(os.path.join(HERE, f"scene_{MAP[name]}.json")))
        P_all = np.array(vf["tracks"][0], float); R_all = np.array(vf["radii"], float)
        eye0 = np.array(vf["source_eye"], float); center = np.array(vf["center"], float)
        rgb = photo(sc["photo"]); h, w = rgb.shape[:2]
        uv = np.array([sc["C"], sc["A"], sc["B"]], float); rpx = np.full(3, float(sc["r"]))
        cand = circles(rgb, sc["r"]); n = len(P_all); trials = []
        perms = itertools.permutations(range(n), 3)
        if name in FIX: perms = [tuple(vf["ball_nodes"].index(k) for k in FIX[name]["nodes"])]
        if name in FIX and FIX[name].get("free_C"):
            perm = perms[0]; Pp = P_all[list(perm)].copy(); rp = R_all[list(perm)]
            def res(x):
                Pq = Pp.copy(); Pq[0, 0] += x[4]; Pq[0, 2] += x[5]
                q, z, f = project(x[:4], Pq, eye0, w / 2, h / 2, False)
                return np.concatenate([(q - uv).ravel(), 0.5 * (rp / np.maximum(z, 1e-3) * f - rpx), 50 * np.maximum(0.05 - z, 0), [0.05 * w * x[4], 0.05 * w * x[5]]])
            bestc = None
            for ff in (0.6, 1.0, 1.6, 2.5):
                sres = least_squares(res, np.r_[rotvec_lookat(eye0, center), np.log(ff * max(w, h)), 0, 0], max_nfev=600)
                if bestc is None or sres.cost < bestc.cost: bestc = sres
            P_all[perm[0], 0] += bestc.x[4]; P_all[perm[0], 2] += bestc.x[5]
            q, z, f = project(bestc.x[:4], P_all[list(perm)], eye0, w / 2, h / 2, False)
            print(name, "C moved", np.round(bestc.x[4:6], 3), flush=True)
            perms = [perm]
        for perm in perms:
            x, err, f = fit(P_all[list(perm)], uv, R_all[list(perm)], rpx, eye0, center, w, h, wt=WT.get(name))
            others = [i for i in range(n) if i not in perm]; oscore = 0.0
            if others and len(cand):
                q, z, _ = project(x, P_all[others], eye0, w / 2, h / 2, False)
                d = np.linalg.norm(q[:, None, :] - cand[None, :, :2], axis=2).min(1)
                inside = (q[:, 0] > 0) & (q[:, 0] < w) & (q[:, 1] > 0) & (q[:, 1] < h) & (z > 0)
                oscore = float(np.mean(np.where(inside, np.minimum(d, 3 * sc["r"]), 3 * sc["r"])))
            trials.append((err + oscore, err, oscore, perm, x, f))
        trials.sort(key=lambda t: t[0]); tot, err, oscore, perm, x, f = trials[0]
        free = False
        if err > 3.0 and False:                                   # 相機位置也微調
            x2, err2, f2 = fit(P_all[list(perm)], uv, R_all[list(perm)], rpx, eye0, center, w, h, free_eye=True, wt=WT.get(name))
            if err2 < err: x, err, f, free = x2, err2, f2, True
        eye = eye0 + (x[4:7] if free else 0); Rm = cv2.Rodrigues(x[:3])[0]
        # 用反推的相機，把我們標的 C、A、B 像素投影到桌面（球心高度 = 半徑）→ 和我們的照片一致的 3D 位置
        rays = np.c_[uv - [w / 2, h / 2], np.full(3, f)] @ Rm
        rr = R_all[list(perm)]; cab = eye + ((rr - eye[1]) / rays[:, 1])[:, None] * rays
        out[name] = dict(vf_scene=f"scene_{MAP[name]}", photo_size=[w, h], K=[[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]],
                         R=Rm.tolist(), eye=eye.tolist(), eye_adjusted=free, eye_shift=float(np.linalg.norm(eye - eye0)),
                         C_A_B_nodes=[vf["ball_nodes"][i] for i in perm], CAB_world=cab.tolist(),
                         CAB_shift_from_vf=np.linalg.norm(cab - P_all[list(perm)], axis=1).tolist(), C_A_B_index=list(perm),
                         reproj_err_px=err, others_err_px=oscore, ball_r_px=sc["r"], n_balls=n,
                         runner_up=(trials[1][0] if len(trials) > 1 else None), best=tot)
        # 疊圖：桌面外框、格線、所有球
        ov = rgb.copy(); cx, cy = w / 2, h / 2
        def pj(P):
            Pc = (np.asarray(P, float) - eye) @ Rm.T; return Pc[:, :2] / Pc[:, 2:3] * f + [cx, cy], Pc[:, 2]
        (sx, sz) = vf["span"]; c0 = center
        for t in np.linspace(-0.5, 0.5, 9):
            for a, b in (([c0[0] + t * sx, 0, c0[2] - sz / 2], [c0[0] + t * sx, 0, c0[2] + sz / 2]),
                         ([c0[0] - sx / 2, 0, c0[2] + t * sz], [c0[0] + sx / 2, 0, c0[2] + t * sz])):
                seg = np.linspace(a, b, 40); q, z = pj(seg); q = q[z > 0]
                cv2.polylines(ov, [np.int32(q)], False, (0, 255, 255) if abs(t) == 0.5 else (0, 200, 255), 3 if abs(t) == 0.5 else 1)
        q, z = pj(P_all)
        for i, (p, r3) in enumerate(zip(q, R_all)):
            if z[i] <= 0: continue
            col = (255, 60, 60) if i in perm else (255, 255, 255)
            cv2.circle(ov, (int(p[0]), int(p[1])), max(3, int(r3 / z[i] * f)), col, 2)
        for k, (p, lab) in enumerate(zip(uv, "CAB")):
            cv2.drawMarker(ov, (int(p[0]), int(p[1])), (0, 255, 0), cv2.MARKER_CROSS, 18, 2)
            cv2.putText(ov, lab, (int(p[0]) + 8, int(p[1]) - 8), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
        im = Image.fromarray(ov); im.save(os.path.join(HERE, f"overlay_{name}.jpg"), quality=90)
        im.thumbnail((480, 480)); t = Image.new("RGB", (480, 500), (20, 20, 20)); t.paste(im, (0, 20))
        cv2_t = np.array(t); cv2.putText(cv2_t, f"{name}=scene_{MAP[name]} err {err:.1f}px others {oscore:.1f}", (4, 15),
                                         cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1)
        tiles.append(Image.fromarray(cv2_t))
        print(name, out[name]["C_A_B_nodes"], f"err {err:.1f}px others {oscore:.1f} f {f:.0f} eye_adj {free} ({out[name]['eye_shift']:.2f})", flush=True)
    sheet = Image.new("RGB", (480 * 4, 500 * 2))
    for i, t in enumerate(tiles): sheet.paste(t, ((i % 4) * 480, (i // 4) * 500))
    sheet.save(os.path.join(HERE, "overlay_all.jpg"), quality=90)
    json.dump(out, open(os.path.join(HERE, "camera_fit.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
