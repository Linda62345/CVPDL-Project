"""子題 2：兩回合物件記憶。

子命令：
  make_input  從第一回合影片（原版或修復版）取最後一幀，產生第二回合的起始圖 + CSV
  state_lock  M4：第二回合裡，第一回合已倒下、且沒被第二回合碰到的骨牌（A 組），
              直接用第二回合第 0 幀的像素鎖住（物件記憶：倒下的東西不會自己站回來）
  evaluate    兩回合評分：A 組是否維持倒下、是否站回來、物件是否完整、B 組是否倒下

A / B 組定義：用第一回合 tracks（從原始起始圖追蹤）的倒下時間：
  A = 第一回合倒下的骨牌；B = 第一回合沒倒、在第二回合應該要倒的骨牌（--b_ids，或自動：其餘骨牌）。
"""
import argparse
import csv
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_video, write_video, detect_pips, table_roi, domino_region  # noqa: E402
from common import load_tracks  # noqa: E402
from evaluate import per_domino_states, fall_times, geom  # noqa: E402


def make_input(args):
    frames, _ = read_video(args.video)
    last = frames[-1]
    # Goal Force 的 dataset 只讀 <csv 所在資料夾>/images/ 裡的圖
    os.makedirs(os.path.join(args.out_dir, "images"), exist_ok=True)
    img_name = args.name + ".png"
    cv2.imwrite(os.path.join(args.out_dir, "images", img_name), cv2.cvtColor(last, cv2.COLOR_RGB2BGR))
    H, W = last.shape[:2]
    row = dict(image=img_name, projectile_force_angle=-1.0, projectile_force_magnitude=-1.0,
               projectile_coordx=args.x, projectile_coordy=H - args.y, projectile_mass=-1,
               target_indirect_force_angle=args.angle, target_indirect_force_magnitude=args.force,
               target_coordx=args.x, target_coordy=H - args.y, target_mass=-1, width=W, height=H,
               caption=args.caption)
    path = os.path.join(args.out_dir, f"{args.name}.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        w.writeheader()
        w.writerow(row)
    print("[make_input]", path)


def groups(t1_tracks, b_ids=None):
    m1, init1 = load_tracks(t1_tracks)
    st1 = per_domino_states(m1, init1)
    ft1 = fall_times(st1["fallen"])
    A = np.nonzero(ft1 >= 0)[0]
    B = np.array(b_ids, int) if b_ids else np.nonzero(ft1 < 0)[0]
    return m1, init1, A, B


def state_lock(args):
    """A 組（第一回合已倒下）的像素在第二回合裡固定成第 0 幀；只有第二回合真的有東西撞到時才放開。"""
    frames, fps = read_video(args.video)
    m2, init2 = load_tracks(args.tracks)
    _, _, A, B = groups(args.t1_tracks, args.b_ids)
    T = min(len(frames), m2.shape[0])
    H, W = frames[0].shape[:2]
    # 第二回合會動的區域：B 組骨牌的遮罩（膨脹）聯集 + 幀差大的區域（球等）
    k = np.ones((15, 15), np.uint8)
    motion = np.zeros((H, W), bool)
    for t in range(T):
        motion |= cv2.dilate(m2[t, B].any(0).astype(np.uint8), k) > 0 if len(B) else False
    lock = np.zeros((H, W), np.uint8)
    for i in A:
        lock |= cv2.dilate(init2[i].astype(np.uint8), np.ones((7, 7), np.uint8))
    lock = (lock > 0) & ~motion
    soft = cv2.GaussianBlur(lock.astype(np.float32), (9, 9), 0)[..., None]
    f0 = frames[0].astype(np.float32)
    out = [(f0 * soft + f.astype(np.float32) * (1 - soft)).clip(0, 255).astype(np.uint8) for f in frames[:T]]
    write_video(args.out, out, fps)
    print(f"[state_lock] locked {lock.mean()*100:.2f}% of pixels (A={len(A)} dominoes) -> {args.out}")


def evaluate2(args):
    frames, _ = read_video(args.video)
    m2, init2 = load_tracks(args.tracks)
    m1, init1, A, B = groups(args.t1_tracks, args.b_ids)
    T = min(len(frames), m2.shape[0])
    m2 = m2[:T]
    N = init1.shape[0]
    g1 = [geom(m) for m in init1]                     # 第一回合起始（直立）幾何
    stood_up = np.zeros(N, bool)
    final_fallen = np.zeros(N, bool)
    lost_final = np.zeros(N, bool)
    moved = np.zeros(N, bool)
    for i in range(N):
        if g1[i] is None:
            continue
        g_start = geom(m2[0, i])
        gT = geom(m2[T - 1, i])
        if gT is None or gT["area"] < 0.2 * g1[i]["area"]:
            lost_final[i] = True
        hs = [geom(m2[t, i]) for t in range(T)]
        hs = [g["h"] / g1[i]["h"] for g in hs if g is not None]
        if gT is not None:
            final_fallen[i] = gT["h"] / g1[i]["h"] < 0.65
        if g_start is not None and hs:
            h0 = g_start["h"] / g1[i]["h"]
            stood_up[i] = h0 < 0.65 and max(hs[-max(1, T // 4):]) > 0.85   # 從倒下回到接近原高
        if g_start is not None and gT is not None:
            inter = (m2[0, i] & m2[T - 1, i]).sum()
            union = (m2[0, i] | m2[T - 1, i]).sum()
            moved[i] = inter / max(1, union) < 0.5
    st2 = per_domino_states(m2, init2)
    bad2 = st2["lost"] | st2["deformed"]
    # 憑空出現的物件：沒被任何追蹤遮罩蓋到的骨牌色像素（終幀減第 0 幀）
    def untracked_cream(t):
        cov = cv2.dilate(m2[t].any(0).astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
        return int(((domino_region(frames[t], roi) > 0) & ~cov).sum())
    roi = table_roi(frames[0].shape)
    res = dict(
        video=os.path.basename(args.video), nA=int(len(A)), nB=int(len(B)),
        extra_cream_px=untracked_cream(T - 1) - untracked_cream(0),
        A_stay_fallen=float(final_fallen[A].mean()) if len(A) else float("nan"),
        A_stood_up=int(stood_up[A].sum()) if len(A) else 0,
        A_lost=int(lost_final[A].sum()) if len(A) else 0,
        A_moved=int(moved[A].sum()) if len(A) else 0,
        A_deform_rate=float(bad2[:, A].mean()) if len(A) else float("nan"),
        B_fell=float(final_fallen[B].mean()) if len(B) else float("nan"),
        B_lost=int(lost_final[B].sum()) if len(B) else 0,
        pips_turn2_start=len(detect_pips(frames[0], roi)),
        pips_turn2_end=len(detect_pips(frames[T - 1], roi)),
    )
    s = json.dumps(res, indent=1)
    print(s)
    if args.out:
        with open(args.out, "w") as f:
            f.write(s)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("make_input")
    a.add_argument("--video", required=True)
    a.add_argument("--out_dir", required=True)
    a.add_argument("--name", required=True)
    a.add_argument("--x", type=int, required=True, help="目標骨牌像素 x")
    a.add_argument("--y", type=int, required=True, help="目標骨牌像素 y（從上往下）")
    a.add_argument("--angle", type=float, required=True)
    a.add_argument("--force", type=float, default=350.0)
    a.add_argument("--caption", required=True)
    b = sub.add_parser("state_lock")
    for p in (b,):
        p.add_argument("--video", required=True)
        p.add_argument("--tracks", required=True)
        p.add_argument("--t1_tracks", required=True)
        p.add_argument("--b_ids", type=int, nargs="*", default=None)
        p.add_argument("--out", required=True)
    c = sub.add_parser("evaluate")
    c.add_argument("--video", required=True)
    c.add_argument("--tracks", required=True)
    c.add_argument("--t1_tracks", required=True)
    c.add_argument("--b_ids", type=int, nargs="*", default=None)
    c.add_argument("--out", default=None)
    args = ap.parse_args()
    {"make_input": make_input, "state_lock": state_lock, "evaluate": evaluate2}[args.cmd](args)


if __name__ == "__main__":
    main()
