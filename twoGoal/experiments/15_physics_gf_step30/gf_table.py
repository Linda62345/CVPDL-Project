"""
15 第 1 步（只用 CPU）：01–11 的直接推力影片（05、07、09、10、11）→ 一支影片一列的資料表。
只用：影片本身、同名的 -text.json（caption）、檔名裡的推的角度 / 力道、08 的驗證器（追蹤）、08 的使用者判斷、
01 / 07 的場景位置和半徑、10 的 forward model（交叉檢查）。不用 12–14 的任何東西。

每一列：
- 設定：場景、實驗、條件、seed、推的角度、力道、caption 寫的 A / B 方向詞
- 物理（physics.py）：打點 b、會不會撞到 A、A 的物理方向（連心線）、母球撞 A 後的方向、往 B 要走的方向和容許誤差
- 影片（追蹤）：母球實際方向、母球有沒有碰到 A、A 實際方向、B 有沒有被撞、順序對不對、撞 A 的球離 B 最近幾個 r
- 使用者判斷（看過的才有）
輸出：results/gf_table.json、results/gf_table.md（含每支影片的表）
用法：goal-force/venv/bin/python twoGoal/experiments/15_physics_gf_step30/gf_table.py
"""
import json, os, re, sys
import numpy as np
import torch
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
V08 = os.path.join(EXP, "08_verify_loop"); sys.path.insert(0, V08); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(EXP, "10_learned_planner"))
from verifier import track_multi, judge_tracks, onset, direction  # noqa: E402
import physics as PH  # noqa: E402
import models as M10  # noqa: E402

# 08 rescore_all.py 的影片清單和使用者判斷（只取定義，不執行它的主程式）
src = open(os.path.join(V08, "rescore_all.py")).read().split("\nrows = []")[0]
src = src.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {V08!r}")
NS = {}; exec(compile(src, "rescore_all.py", "exec"), NS)
USER, videos = NS["USER"], NS["videos"]

WM = M10.WorldModel(); WM.load_state_dict(torch.load(os.path.join(EXP, "10_learned_planner", "ckpt", "world.pt"), map_location="cpu")); WM.eval()


def wm10_dirA(S, phi, dist=652.0):
    """10 的 forward model：物理上 A 往哪走（10 用 y 向上的座標）。dist = 力道 400 時母球走的距離（06 校準）。"""
    C, A, B = S["C"], S["A"], S["B"]
    sv = np.array([[C[0], PH.H - C[1], A[0], PH.H - A[1], B[0], PH.H - B[1], S["r"]]], np.float32)
    with torch.no_grad():
        lv, _, dA, _ = WM(sv, np.array([phi]), np.array([dist]))
    return round(float(np.degrees(np.arctan2(dA[0, 1], dA[0, 0])) % 360), 1)


def user_of(v, exp):
    rel = os.path.relpath(v, EXP); u = USER.get(rel) or USER.get(os.path.relpath(os.path.realpath(v), EXP))
    if u is None and exp == "07":
        u = USER.get(re.sub(r"outputs/pool\w+/", "outputs/", rel))
    return u["user_verdict"] if u else ""


def row_for(exp, cond, sc, seed, v):
    m = re.search(r"prj_force_([\-\d.]+)__prj_angle_([\-\d.]+)", v)
    force, phi = float(m.group(1)), float(m.group(2))
    if force <= 0: return None                          # 只要直接推力的影片
    S = PH.scene(sc); r = S["r"]
    cap = json.load(open(re.sub(r"-preview_step\d+", "", v)[:-4] + "-text.json"))["text_prompt"]; capA, capB = PH.caption_dirs(cap)
    phys = PH.first_collision(S, phi)
    tr = track_multi(v, [S["C"], S["A"], S["B"]], r)
    j = judge_tracks(tr, S["thA"], S["thB"], r); pc, pa, pb = tr
    oc = onset(pc); dirC, _ = direction(pc, oc, k=8)
    # 撞 A 的球（接力 = A、開侖 = 母球）在碰到 A 之後離 B 最近幾個 r
    i0 = j["A_contact_frame"] if j["A_contact"] else 0
    hitter = pa if S["kind"] == "chain" else pc
    minB = float(np.min(np.linalg.norm(hitter[i0:] - pb[i0:], axis=1)) / r) if len(hitter) > i0 else None
    # 母球碰到 A 之後的方向（接力和開侖都記：Goal Force 有時會換成母球去撞 B）
    cue_after = None
    if j["A_contact"]:
        k = min(i0 + 10, len(pc) - 1); d = pc[k] - pc[i0]
        if np.linalg.norm(d) > 3: cue_after = round(PH.ang(d), 1)
    toB, tol = PH.to_B(S, Pc=phys.get("Pc"))
    Pc = PH.contact_point(S, phi, phys)
    toB_A, tol_A = PH.to_B(S, "chain"); toB_C, tol_C = PH.to_B(S, "carom", Pc)
    minB_A = float(np.min(np.linalg.norm(pa[i0:] - pb[i0:], axis=1)) / r); minB_C = float(np.min(np.linalg.norm(pc[i0:] - pb[i0:], axis=1)) / r)
    return dict(exp=exp, cond=cond, scene=sc, kind=S["kind"], seed=seed, angle=phi, force=force, capA=capA, capB=capB,
                b=phys["b"], phys_hit=phys["hit"], B_first=phys["B_first"], loc=phys.get("loc"), cue_after_phys=phys.get("cue_after"),
                wm10_loc=wm10_dirA(S, phi) if phys["hit"] else None, toB=round(toB, 1), tolB=round(tol, 1),
                toB_A=round(toB_A, 1), tol_A=round(tol_A, 1), toB_C=round(toB_C, 1), tol_C=round(tol_C, 1),
                minB_A=round(minB_A, 2), minB_C=round(minB_C, 2),
                dirC=None if dirC is None else round(dirC, 1), A_contact=int(j["A_contact"]), A_moved=int(j["onset_A"] >= 0 and j["distA"] > 10),
                dirA=j["dirA"], distA=j["distA"], cue_after=cue_after, B_moved=int(j["B_moved"]), B_hit=int(j["B_hit"]),
                seq_ok=int(j["seq_ok"]), minB_r=None if minB is None else round(minB, 2), score=j["score"],
                user=user_of(v, exp), file=os.path.relpath(v, EXP), caption=cap)


def main():
    rows = []
    for exp, cond, sc, seed, v in videos():
        r = row_for(exp, cond, sc, seed, v)
        if r is None: continue
        rows.append(r); print(exp, cond, sc, seed, r["angle"], "b", r["b"], "dirA", r["dirA"], "seq", r["seq_ok"], r["user"], flush=True)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(rows, open(os.path.join(HERE, "results", "gf_table.json"), "w"), indent=1, ensure_ascii=False)
    f = lambda x: "—" if x is None else x
    L = ["# 15 第 1 步：01–11 直接推力影片的資料表（`gf_table.py`）", "",
         f"- {len(rows)} 支影片；使用者判成功 {sum(r['user'] == 'success' for r in rows)}、判失敗 {sum(r['user'] in ('fail', 'near_miss') for r in rows)}、"
         f"沒看過 {sum(not r['user'] for r in rows)}。",
         "- b：瞄準線離 A 中心 ÷ 2r（|b| < 1 物理上會撞到）。物理 A：撞擊時的連心線。capA：caption 寫的 A 方向。minB：撞 A 的球（接力 A、開侖母球）離 B 最近幾個 r（< 2.6 = 碰到）。",
         "", "| 實驗 | 條件 | 場景 | seed | 推 | b | 物理 A | 10 WM | capA | 母球實際 | 碰 A | A 實際 | 開侖母球撞 A 後（物理 / 實際） | 往 B | minB | 順序 | 使用者 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['exp']} | {r['cond']} | {r['scene']} | {r['seed']} | {r['angle']} | {r['b']} | {f(r['loc'])} | {f(r['wm10_loc'])} | {f(r['capA'])} | "
                 f"{f(r['dirC'])} | {r['A_contact']} | {f(r['dirA'])} | {(str(f(r['cue_after_phys'])) + ' / ' + str(f(r['cue_after']))) if r['kind'] == 'carom' else '—'} | "
                 f"{r['toB']}±{r['tolB']} | {f(r['minB_r'])} | {r['seq_ok']} | {r['user'] or '—'} |")
    open(os.path.join(HERE, "results", "gf_table.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[:5]))


if __name__ == "__main__":
    main()
