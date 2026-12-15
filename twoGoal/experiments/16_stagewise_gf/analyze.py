"""
16：每一段影片的檢查（CPU）。回傳 dict(pass, diag, …)：diag 是失敗原因（反思表用），pass 時附切點和量到的位置、方向。
  stage1(video, S, cand)               母球 → A
  hit_stage(video, starts, r, ...)     撞 B 的那段（接力 / 開侖第 2 段、bank 第 3 段）
  bank_stage2(video, starts, r, ...)   bank 第 2 段：A 撞邊反彈
"""
import numpy as np
import seg


def _pos(tr, i):
    return [t[min(i, len(t) - 1)].tolist() for t in tr]


def b_done(pB, hitters, r, start=0):
    """B 有沒有被（hitters 裡某顆球）撞而動：(done, early, 誰撞的 index, 距離/r)。"""
    ob = seg.onset(pB[start:]); ob = ob + start if ob >= 0 else -1
    if ob < 0 or np.linalg.norm(pB[-1] - pB[ob]) < 10: return False, False, None, None
    ds = [min(np.linalg.norm(h[k] - pB[k]) for k in range(max(ob - 2, 0), min(ob + 3, len(pB)))) / r for h in hitters]
    j = int(np.argmin(ds))
    return True, bool(ds[j] > seg.EARLY_B_R), j, round(float(ds[j]), 2)


def stage1(video, S, cand):
    r = S["r"]; tr = seg.track(video, [S["C"], S["A"], S["B"]], r)
    if tr is None: return dict(passed=False, diag="track_fail")
    pc, pa, pb = tr; n = len(pa)
    e, d, oc, oa = seg.early(pc, pa, r)
    out = dict(onset_cue=oc, onset_A=oa, early_d=d)
    if e: return dict(out, passed=False, diag="early_A")
    if oc < 0: return dict(out, passed=False, diag="cue_still")
    if oa < 0: return dict(out, passed=False, diag="A_still")
    ic, dmin = seg.contact_frame(pc, pa, r, oa + 3); out["contact"] = ic; out["contact_d"] = round(dmin, 2)
    if ic < 0: return dict(out, passed=False, diag="no_contact")
    # 整個順序在第 1 段就做完了（B 也被對的球撞到）→ 不用第 2 段
    hitter = pa if S["kind"] in ("chain", "bank") else pc
    bd, be, j, bdist = b_done(pb, [hitter, pc if hitter is pa else pa], r, start=oa)
    kind = S["kind"]
    cut = max(oa, ic) + seg.MEAS_SKIP + seg.MEAS_K
    out["cut"] = cut
    # 使用者的成功定義（08 的 seq_ok）：B 被母球或 A 撞到都算 → 第 1 段已經做完整個順序
    if bd and not be and kind != "bank":
        return dict(out, passed=True, diag="complete_in_stage1", complete=True)
    if bd and be: return dict(out, passed=False, diag="B_early_s1")
    if cut >= n - 6: return dict(out, passed=False, diag="too_late")
    obb = seg.onset(pb)
    if 0 <= obb <= cut: return dict(out, passed=False, diag="B_early_s1")
    thA_m, distA = seg.heading(pa, oa, skip=seg.MEAS_SKIP); out["thA_meas"] = thA_m
    if thA_m is None: return dict(out, passed=False, diag="A_still")
    out["delta"] = round(seg.sdiff(thA_m, cand["thA"]), 1)
    pos = _pos(tr, cut); out["pos_cut"] = pos
    if kind == "chain":
        h = seg.ray_hit(np.array(pos[1]), thA_m, np.array(pos[2]), r)
        out["hitter_dir"] = thA_m
    elif kind == "carom":
        thC, dC = seg.heading(pc, max(oa, ic), skip=seg.MEAS_SKIP); out["hitter_dir"] = thC
        if thC is None: return dict(out, passed=False, diag="cue_stopped")
        if seg.ray_hit(np.array(pos[1]), thA_m, np.array(pos[2]), r): return dict(out, passed=False, diag="dir_miss", why="A heads to B")
        h = seg.ray_hit(np.array(pos[0]), thC, np.array(pos[2]), r)
    else:
        out["hitter_dir"] = thA_m
        h = dict(thB=S["thB"]) if abs(out["delta"]) <= 30 else None
    if h is None: return dict(out, passed=False, diag="dir_miss")
    # 撞 B 的球的速度（px/幀），給第 2 段延後目標力用
    P = pa if kind != "carom" else pc
    out["speed"] = round(float(np.linalg.norm(P[cut] - P[max(cut - 4, 0)]) / 4), 2)
    out["pred"] = h
    return dict(out, passed=True, diag="ok")


def hit_stage(video, starts, r, hitter=0):
    """starts = [撞 B 的球, B, 另一顆]。通過 = B 被撞 B 的球撞到而動、沒有提早動。"""
    tr = seg.track(video, starts, r)
    if tr is None: return dict(passed=False, diag="track_fail")
    ph, pb, po = tr
    e, d, oh, ob = seg.early(ph, pb, r, seg.EARLY_B_R)
    out = dict(onset_hitter=oh, onset_B=ob, early_d=d)
    bd, be, j, bdist = b_done(pb, [ph, po], r)
    out.update(B_moved=bd, B_hit_by=j, B_hit_d=bdist)
    if bd and j == 1 and not be: return dict(out, passed=False, diag="wrong_hitter")
    if e: return dict(out, passed=False, diag="early_B")
    if oh < 0: return dict(out, passed=False, diag="hitter_still")
    if not bd: return dict(out, passed=False, diag="B_not_hit")
    thB_m, _ = seg.heading(pb, ob); out["thB_meas"] = thB_m
    return dict(out, passed=True, diag="ok")


def bank_stage2(video, starts, r, th_exp):
    """starts = [A, B, 母球]。A 撞邊反彈：找轉彎的幀，切在轉彎後 MEAS_K 幀，量反彈後的方向，預測會不會撞到 B。
    A 在這段就撞到 B → 完成。"""
    tr = seg.track(video, starts, r)
    if tr is None: return dict(passed=False, diag="track_fail")
    pa, pb, pc = tr; n = len(pa)
    oa = seg.onset(pa); out = dict(onset_A=oa)
    if oa < 0: return dict(out, passed=False, diag="hitter_still")
    bd, be, j, bdist = b_done(pb, [pa, pc], r)
    ib = seg.bounce_frame(pa, oa); out["bounce"] = ib
    if bd and j == 0 and not be and ib >= 0:
        return dict(out, passed=True, diag="complete_in_stage2", complete=True)
    if bd and be: return dict(out, passed=False, diag="early_B")
    if ib < 0: return dict(out, passed=False, diag="no_bounce")
    cut = ib + seg.MEAS_SKIP + seg.MEAS_K; out["cut"] = cut
    if cut >= n - 6: return dict(out, passed=False, diag="too_late")
    th, _ = seg.heading(pa, ib, skip=seg.MEAS_SKIP); out["thA_after"] = th
    pos = _pos(tr, cut); out["pos_cut"] = pos
    h = None if th is None else seg.ray_hit(np.array(pos[0]), th, np.array(pos[1]), r)
    if h is None: return dict(out, passed=False, diag="dir_miss")
    out["speed"] = round(float(np.linalg.norm(pa[cut] - pa[max(cut - 4, 0)]) / 4), 2); out["pred"] = h
    return dict(out, passed=True, diag="ok")
