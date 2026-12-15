"""
11 第一步：把現有「直接力推母球」的影片全部追蹤一次，存下三顆球每幀的位置，當作「Goal Force 的物理」的資料。
來源：08_verify_loop/results/rescore_all.json 裡 prj_angle 不是 -1 的影片（05 B2、07 B2v2/B2naive、09、10）。
輸出：data/tracks.npz（每支影片：C、A、B 的 (81, 2) 軌跡，像素、影像座標 y 向下）＋ data/meta.json
用法：goal-force/venv/bin/python twoGoal/experiments/11_wm_plan/wm/track_videos.py
"""
import json, os, re, sys
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
from verifier import track_multi  # noqa: E402
SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}


def work(r):
    sc = r["scene"]; s = SUMM[f"{sc}_arrowA_goal"]; p = PLANS[sc]
    tr = track_multi(os.path.join(EXP, r["file"]), [s["C"], s["A"], s["B"]], p["r_px"])
    if tr is None:
        return None
    n = min(len(t) for t in tr)
    return r, np.stack([t[:n] for t in tr], 1)   # (T, 3, 2)


def main():
    rows = json.load(open(os.path.join(EXP, "08_verify_loop", "results", "rescore_all.json")))
    vids = []
    for r in rows:
        m = re.search(r"prj_force_([\d.]+)__prj_angle_([\d.]+)", r["file"])
        if m and r["exp"] in ("05", "07", "09", "10"):
            vids.append(dict(r, push_angle=float(m.group(2)), force=float(m.group(1))))
    with Pool(12) as pool:
        out = [o for o in pool.map(work, vids) if o is not None]
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    meta = []; arrs = {}
    for k, (r, t) in enumerate(out):
        arrs[f"v{k}"] = t
        meta.append({kk: r[kk] for kk in ("exp", "cond", "scene", "seed", "seq_ok", "final", "user", "file", "push_angle", "force")} | {"key": f"v{k}"})
    np.savez_compressed(os.path.join(HERE, "data", "tracks.npz"), **arrs)
    json.dump(meta, open(os.path.join(HERE, "data", "meta.json"), "w"), indent=1)
    print(len(meta), "videos tracked")


if __name__ == "__main__":
    main()
