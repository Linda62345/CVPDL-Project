"""把 twoGoal（Goal Force）生成的影片變成 ViewForce 3D 模型裡的球路，可以從任何視角重播。

流程（只用 CPU）：
1. 追蹤：08 驗證器的 track_multi，從影片第 0 幀的 C、A、B 開始追。
2. 影片座標 → 原照片座標：影片是原照片 crop_box 裁切後縮放成 832×480（01_baseline/scenes_summary.json）。
3. 原照片座標 → 3D 桌面：用 ../vf_scenes/camera_fit.json 反推的相機，射線打到「球心高度 = 球半徑」的平面。
4. 輸出 viewer/models/<id>.json（ViewForce 檢視器的格式：每幀所有球的位置；其他球不動）和追蹤檢查影片 check/<id>_track.mp4。
"""
import json, os, shutil, sys
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, "../../../.."))
EXP = os.path.join(PROJ, "twoGoal/experiments")
sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
from verifier import track_multi  # noqa: E402

VF = os.path.join(HERE, "../vf_scenes")
CAM = json.load(open(os.path.join(VF, "camera_fit.json")))
SUMM = {s["scene"]: s for s in json.load(open(os.path.join(EXP, "01_baseline/scenes_summary.json")))}
# 實驗 17 使用者確認成功（＋1 支幾乎成功）的影片
VIDEOS = [("g1_pool1", "pool1"), ("g2_pool2", "pool2"), ("g1_pool8", "pool8"), ("g2_pool8", "pool8"), ("g1_pool4", "pool4")]


def video_of(tid, sc):
    d = os.path.join(EXP, "17_learned_alt_plan/outputs", sc, tid)
    v = [f for f in os.listdir(d) if f.endswith(".mp4") and "seed_" in f and f.split("seed_")[1].split(".")[0].isdigit()
         and "-" not in f.split("seed_")[1]]
    return os.path.join(d, v[0])


def to_table(cam, uv, radius):
    K = np.array(cam["K"]); R = np.array(cam["R"]); eye = np.array(cam["eye"])
    d = np.c_[uv, np.ones(len(uv))] @ np.linalg.inv(K).T @ R          # 世界座標的射線方向
    t = (radius - eye[1]) / d[:, 1]
    return eye + t[:, None] * d


def smooth(p, k=5):
    pad = np.pad(p, ((k // 2, k // 2), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, j], np.ones(k) / k, mode="valid") for j in range(p.shape[1])], 1)


DRAG = 0.55     # ViewForce physics.mjs 的滾動阻力：v(t) = v0·e^(−0.55 t)（和尺度無關）
REST = 0.9      # 碰桌邊的反彈係數（同 physics.mjs）


def exit_frame(p, w, h, r):
    """球心離影片邊緣 < 1 個半徑、而且正在往外走的第一幀；之後追蹤不可信。"""
    for i in range(3, len(p)):
        x, y = p[i]; v = p[i] - p[i - 3]
        near = min(x, y, w - x, h - y) < r
        outward = (x < r and v[0] < 0) or (y < r and v[1] < 0) or (w - x < r and v[0] > 0) or (h - y < r and v[1] > 0)
        if near and outward and np.linalg.norm(v) > 3: return i
    return None


def extrapolate(wk, raw, i0, fps, radius, center, span, k=3):
    """出畫面後：用出畫面前 k 幀的速度，照 ViewForce 的阻力在桌面上滑停，碰到桌邊就反彈。"""
    wk = wk.copy(); dt = 1.0 / fps; j = max(1, i0)
    v = (raw[j] - raw[max(0, j - k)]) / (dt * min(k, j)); v[1] = 0; pos = raw[j].copy()
    wk[j] = pos
    lo = np.array([center[0] - span[0] / 2 + radius, 0, center[2] - span[1] / 2 + radius])
    hi = np.array([center[0] + span[0] / 2 - radius, 0, center[2] + span[1] / 2 - radius])
    for i in range(j + 1, len(wk)):
        pos = pos + v * dt; v = v * np.exp(-DRAG * dt)
        for a in (0, 2):
            if pos[a] < lo[a]: pos[a] = 2 * lo[a] - pos[a]; v[a] = -REST * v[a]
            if pos[a] > hi[a]: pos[a] = 2 * hi[a] - pos[a]; v[a] = -REST * v[a]
        wk[i] = pos
    return wk


def main():
    os.makedirs(os.path.join(HERE, "check"), exist_ok=True); os.makedirs(os.path.join(HERE, "viewer/models"), exist_ok=True)
    index = []
    for tid, sc in VIDEOS:
        video = video_of(tid, sc); s = SUMM[sc]; box = s["crop_box"]; scale = 832.0 / (box[2] - box[0])
        cam = CAM[sc]; vfs = json.load(open(os.path.join(VF, f"{cam['vf_scene']}.json")))
        starts = [np.array(s[k], float) for k in ("C", "A", "B")]
        r_vid = float({p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2/plans.json")))}[sc]["r_px"])
        tr = track_multi(video, starts, r_vid)
        tr = [np.asarray(t, float) for t in tr]; n = min(len(t) for t in tr); tr = [t[:n] for t in tr]
        fps = cv2.VideoCapture(video).get(cv2.CAP_PROP_FPS) or 16.0
        # 檢查影片：追蹤點 + 軌跡
        vc = cv2.VideoCapture(video); w = int(vc.get(3)); h = int(vc.get(4))
        vw = cv2.VideoWriter(os.path.join(HERE, "check", f"{tid}_track.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        cols = [(255, 255, 255), (0, 0, 255), (0, 255, 255)]
        for i in range(n):
            ok, f = vc.read()
            if not ok: break
            for k in range(3):
                cv2.polylines(f, [np.int32(tr[k][:i + 1])], False, cols[k], 1)
                cv2.circle(f, tuple(np.int32(tr[k][i])), 9, cols[k], 2)
                cv2.putText(f, "CAB"[k], tuple(np.int32(tr[k][i]) + [10, -10]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, cols[k], 2)
            cv2.putText(f, f"{tid} frame {i}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            vw.write(f)
            if i in (0, n // 4, n // 2, 3 * n // 4, n - 1): cv2.imwrite(os.path.join(HERE, "check", f"{tid}_f{i:03d}.jpg"), f)
        vw.release()
        # 影片 → 原照片 → 3D 桌面
        P_all = np.array(vfs["tracks"][0], float); R_all = np.array(vfs["radii"], float)
        idx = cam["C_A_B_index"]; P_all[idx] = np.array(cam["CAB_world"])  # 和照片一致的 C、A、B 起點
        world = []; lost = []
        for k in range(3):
            uv_photo = tr[k] / scale + [box[0], box[1]]
            raw = to_table(cam, uv_photo, R_all[idx[k]]); wk = smooth(raw)
            i0 = exit_frame(tr[k], w, h, r_vid)
            if i0 is not None: wk = extrapolate(wk, raw, i0, fps, R_all[idx[k]], vfs["center"], vfs["span"])
            world.append(wk); lost.append(i0)
        frames = []
        for i in range(n):
            pos = P_all.copy()
            for k in range(3): pos[idx[k]] = world[k][i]
            frames.append(np.round(pos, 5).tolist())
        travel = [float(np.linalg.norm(np.diff(world[k], axis=0), axis=1).sum() / R_all[idx[k]]) for k in range(3)]
        out = dict(vfs); out.update(scene=tid, tracks=frames, fps=float(fps), source="twoGoal 17 " + os.path.basename(video),
                                   photo_camera=dict(eye=cam["eye"], R=cam["R"], f=cam["K"][0][0], size=cam["photo_size"]),
                                   cab_nodes=cam["C_A_B_nodes"], travel_in_ball_radii=travel, exit_frame=lost)
        json.dump(out, open(os.path.join(HERE, "viewer/models", f"{tid}.json"), "w"))
        shutil.copy(os.path.join(VF, f"{cam['vf_scene']}.glb"), os.path.join(HERE, "viewer/models", f"{tid}.glb"))
        index.append(dict(id=tid, scene=sc, frames=n, fps=fps, travel_in_ball_radii=travel))
        print(tid, sc, "frames", n, "exit", lost, "travel(r) C/A/B", [round(x, 1) for x in travel], flush=True)
    json.dump(index, open(os.path.join(HERE, "viewer/models/replays.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
