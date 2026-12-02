"""
分析力道校準影片：追蹤被施力的那顆球（direct = 母球、goal = A 球），量出
- path_px：整支影片裡的總路徑長度
- disp_px：起點到終點的直線距離
- move_frame：球開始移動的幀
- decel_px：開始移動後，速度隨時間線性下降的斜率（px/s²），給規劃器 v2 當阻力
再對每種力道取平均，擬合「力道 → 移動距離」，寫到 results/calib.json，並畫圖 results/calib.png。

追蹤方法：在第 0 幀以球心為中心取一塊模板，之後每一幀只在上一個位置附近（±40 px）做模板比對（OpenCV TM_CCOEFF_NORMED），
模板每幀用新位置更新一點點（避免光影變化）。球被球桿擋住或比對分數太低時，沿用上一幀的位置。
用法：goal-force/venv/bin/python twoGoal/experiments/06_force_calibration/analyze_calib.py [影片資料夾] [csv 資料夾]
"""
import csv, glob, json, os, re, sys
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 15
H = 480


def track(video, x0, y0, r=14, search=40, min_score=0.45):
    vc = cv2.VideoCapture(video)
    ok, f = vc.read()
    if not ok:
        return None
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
    x, y = float(x0), float(y0)
    tpl = g[int(y) - r:int(y) + r + 1, int(x) - r:int(x) + r + 1].copy()
    pts, scores = [(x, y)], [1.0]
    while True:
        ok, f = vc.read()
        if not ok:
            break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
        xa, ya = int(max(x - search - r, 0)), int(max(y - search - r, 0))
        xb, yb = int(min(x + search + r + 1, g.shape[1])), int(min(y + search + r + 1, g.shape[0]))
        win = g[ya:yb, xa:xb]
        if win.shape[0] <= tpl.shape[0] or win.shape[1] <= tpl.shape[1]:
            pts.append((x, y)); scores.append(0.0); continue
        m = cv2.matchTemplate(win, tpl, cv2.TM_CCOEFF_NORMED)
        _, sc, _, loc = cv2.minMaxLoc(m)
        if sc >= min_score:
            x, y = xa + loc[0] + r, ya + loc[1] + r
            new = g[int(y) - r:int(y) + r + 1, int(x) - r:int(x) + r + 1]
            if new.shape == tpl.shape:
                tpl = 0.8 * tpl + 0.2 * new
        pts.append((x, y)); scores.append(float(sc))
    return np.array(pts), np.array(scores)


def stats(p):
    step = np.linalg.norm(np.diff(p, axis=0), axis=1)
    step_s = np.convolve(step, np.ones(5) / 5, mode="same")           # 平滑後的每幀速度（px/幀）
    path = float(step.sum()); disp = float(np.linalg.norm(p[-1] - p[0]))
    moving = np.nonzero(step_s > 1.0)[0]
    move_frame = int(moving[0]) if len(moving) else -1
    decel = None
    if len(moving) > 10:
        k = int(np.argmax(step_s))                                     # 速度最高點之後當作只受阻力減速
        seg = step_s[k:]
        if len(seg) > 8:
            t = np.arange(len(seg)) / FPS
            slope = np.polyfit(t, seg * FPS, 1)[0]                       # px/s per s
            decel = float(-slope)
    return dict(path_px=round(path, 1), disp_px=round(disp, 1), move_frame=move_frame,
                v_max_px_s=round(float(step_s.max() * FPS), 1), decel_px=None if decel is None else round(decel, 2))


def main(vdir=os.path.join(HERE, "outputs"), cdir=os.path.join(HERE, "data")):
    rows = []
    for tl in glob.glob(os.path.join(vdir, "timings.jsonl")):
        for line in open(tl):
            e = json.loads(line)
            if e.get("event") != "video":
                continue
            c = os.path.join(cdir, os.path.basename(e["csv"]))
            v = os.path.join(vdir, os.path.basename(e["video"]))
            if not (os.path.exists(c) and os.path.exists(v)):
                continue
            r = next(csv.DictReader(open(c)))
            tag = os.path.basename(c)[:-4]
            kind = "direct" if float(r["projectile_force_magnitude"]) > 0 else "goal"
            if kind == "direct":
                x0, y0, F = float(r["projectile_coordx"]), H - float(r["projectile_coordy"]), float(r["projectile_force_magnitude"])
            else:
                x0, y0, F = float(r["target_coordx"]), H - float(r["target_coordy"]), float(r["target_indirect_force_magnitude"])
            # 最終影片（沒有疊字）才拿來追蹤
            tr = track(v, x0, y0)
            if tr is None:
                continue
            p, sc = tr
            st = stats(p)
            st.update(tag=tag, scene=tag.split("_")[0], kind=kind, F=F, low_score_frames=int((sc < 0.45).sum()))
            rows.append(st)
            print(st, flush=True)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(rows, open(os.path.join(HERE, "results", "tracks.json"), "w"), indent=1)
    calib = {}
    for kind in ("direct", "goal"):
        rs = [r for r in rows if r["kind"] == kind]
        if not rs:
            continue
        Fs = sorted(set(r["F"] for r in rs))
        px = [float(np.mean([r["path_px"] for r in rs if r["F"] == F])) for F in Fs]
        calib[kind] = dict(F=Fs, px=[round(x, 1) for x in px])
    dec = [r["decel_px"] for r in rows if r["kind"] == "direct" and r["decel_px"] and r["decel_px"] > 0]
    if dec:
        calib["decel_px"] = round(float(np.median(dec)), 2)
    calib["note"] = "px = 影片中球的總路徑（各場景平均）；decel_px = 直接力影片中母球減速度的中位數"
    json.dump(calib, open(os.path.join(HERE, "results", "calib.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(calib, ensure_ascii=False))
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6, 4))
        for kind, mk in (("direct", "o"), ("goal", "s")):
            for scn in sorted(set(r["scene"] for r in rows)):
                rs = sorted([r for r in rows if r["kind"] == kind and r["scene"] == scn], key=lambda r: r["F"])
                if rs:
                    ax.plot([r["F"] for r in rs], [r["path_px"] for r in rs], marker=mk, label=f"{kind} {scn}")
        Fl = np.linspace(30, 400, 50)
        ax.plot(Fl, 832 / 8 + 3 * 832 / 8 * (Fl - 30) / 370, "k--", label="blob travel (formula)")
        ax.set_xlabel("Goal Force magnitude"); ax.set_ylabel("ball path length in video (px)"); ax.legend(fontsize=7); ax.grid(alpha=.3)
        fig.tight_layout(); fig.savefig(os.path.join(HERE, "results", "calib.png"), dpi=120)
    except Exception as ex:  # noqa: BLE001
        print("plot skipped:", ex)


if __name__ == "__main__":
    main(*sys.argv[1:])
