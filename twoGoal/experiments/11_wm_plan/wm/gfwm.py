"""
11：「Goal Force 校正版」world model（GF-WM）。
不是真實撞球物理，而是用 53 支直接力影片的追蹤結果（analyze.py）量出 Goal Force 實際演出的規則，再加上不確定性，用 Monte Carlo 預測成功機率。

一次推法（母球方向 φ）的預測：
  1. 母球沿 φ 直線前進（影片裡母球方向誤差中位數約 3°，這裡給 σ = 4°），最多走 600 px（量到碰 A 前最遠 447 px）。不碰邊：碰到畫面邊框就算出界。
     **吸附**：照幾何會錯過 A 的推法，影片裡有一半（5/10）母球會轉彎去撞 A（caption 寫了「母球撞 A」）。
     所以錯過 A 時，以 P_SNAP = 0.5 的機率把母球方向改成「母球 → A」（± 半個可撞角度）。
  2. 母球路徑碰到 A（球心距離 2r）→ A 的方向：
     - 以 P_CAP_A = 0.74 的機率照 caption 寫的 A 方向走（± 20°）：影片裡 A 的方向和 caption 的方向詞在 45° 內的比例 74%（誤差中位數 19°），
     - 否則照物理：碰撞時的連心線 + 雜訊（依切球角變大：正面 15°、中等 25–30°、薄切 56°），物理在 45° 內只有 53%。
  3. A 被撞後滾的距離：中位數 400 px，對數常態（量到全部 312、p25 177、p75 519；特寫的 pool8 是 517，取中間）。
  4. 母球碰 A 後：照 90° 規則偏出去（σ 35°），再滾約 210 px（量到 p25 160、p75 287）。
  5. B 被撞：A（接力）或母球（開侖）的路徑碰到 B，而且距離在滾得到的範圍內。
     caption 寫開侖（母球偏出去撞 B）時，母球碰 A 後有 P_SNAP_B 的機率轉向 B（吸附套用到第二個目標；開侖 caption 的影片裡 B 被撞的比例約 5/18，所以比 P_SNAP 低）。
     B 的方向：以 P_CAP_B = 0.68 的機率照 caption 的 B 方向（± 23°），否則碰撞時的連心線 + σ 25°。
  所以動作 = 推的方向 + caption（打法、A 的方向詞、B 的方向詞）。
輸出（N 次取樣的比例）：
  p_seq  = 母球先碰 A、之後 B 被撞（使用者的成功定義）
  p_full = p_seq 且 A、B 方向都在目標 45° 內（原始計劃書的雙目標成功）
  mean_dirA / mean_dirB、碰 B 的是誰（chain / carom）
"""
import numpy as np

W, H = 832, 480
CUE_RANGE = 600.0; CUE_SIG = 4.0
A_RANGE_MED = 400.0; A_RANGE_LOGSIG = 0.55
CUE_POST_MED = 210.0; CUE_POST_LOGSIG = 0.35; CUE_POST_SIG = 35.0
B_SIG = 25.0
TOL = 45.0
P_SNAP = 0.5
P_SNAP_B = 0.25
P_CAP_A = 0.74; CAP_A_SIG = 20.0
P_CAP_B = 0.68; CAP_B_SIG = 23.0


def a_sigma(cut):
    c = np.abs(cut)
    return np.where(c < 15, 15.0, np.where(c < 35, 25.0, np.where(c < 60, 30.0, 55.0)))


def u(deg):
    t = np.radians(deg); return np.stack([np.cos(t), np.sin(t)], -1)


def angof(v):
    return np.degrees(np.arctan2(v[..., 1], v[..., 0])) % 360


def sd(a, b):
    return (a - b + 180) % 360 - 180


def ray_hit(P, d, Q, R):
    """從 P 沿單位向量 d 前進，第一次和 Q 的距離 = R 時走了多遠；碰不到回傳 inf。P,d: (N,2)，Q: (2,)"""
    w = Q - P; b = np.sum(w * d, -1); c = np.sum(w * w, -1) - R * R
    disc = b * b - c
    t = b - np.sqrt(np.maximum(disc, 0))
    return np.where((disc >= 0) & (t > 0), t, np.inf)


def exit_dist(P, d, r):
    """沿 d 走到畫面邊框（球心離邊 r）的距離。"""
    with np.errstate(divide="ignore", invalid="ignore"):
        tx = np.where(d[:, 0] > 0, (W - r - P[:, 0]) / d[:, 0], np.where(d[:, 0] < 0, (r - P[:, 0]) / d[:, 0], np.inf))
        ty = np.where(d[:, 1] > 0, (H - r - P[:, 1]) / d[:, 1], np.where(d[:, 1] < 0, (r - P[:, 1]) / d[:, 1], np.inf))
    return np.minimum(tx, ty)


def predict(C, A, B, r, phi, thA=None, thB=None, capA=None, capB=None, kind=None, n=400, seed=0):
    """C、A、B：像素，y 向上。phi：推的方向（度）。capA、capB：caption 寫的 A、B 方向（度，None = caption 沒寫方向）；kind：caption 寫的打法 chain / carom。"""
    rng = np.random.default_rng(seed)
    C, A, B = (np.asarray(x, float) for x in (C, A, B))
    P0 = np.repeat(C[None], n, 0)
    ca = angof(A - C); half = np.degrees(np.arcsin(min(1.0, 2 * r / np.linalg.norm(A - C))))
    miss = abs(sd(phi, ca)) > half
    snap = miss & (rng.random(n) < P_SNAP)
    dC = u(np.where(snap, ca + rng.normal(0, half / 2, n), phi + rng.normal(0, CUE_SIG, n)))
    tA = ray_hit(P0, dC, A, 2 * r)
    tB_direct = ray_hit(P0, dC, B, 2 * r)
    lim = np.minimum(CUE_RANGE, exit_dist(P0, dC, r))
    hitA = (tA < lim) & (tA < tB_direct)
    Pc = P0 + dC * np.where(np.isfinite(tA), tA, 0)[:, None]          # 母球碰 A 時的位置
    loc = angof(A[None] - Pc)                                          # 連心線方向
    cut = sd(angof(dC), loc)
    dirA = (loc + rng.normal(0, 1, n) * a_sigma(cut)) % 360
    if capA is not None:
        useA = rng.random(n) < P_CAP_A
        dirA = np.where(useA, (capA + rng.normal(0, CAP_A_SIG, n)) % 360, dirA)
    dA = u(dirA)
    rangeA = A_RANGE_MED * np.exp(rng.normal(0, A_RANGE_LOGSIG, n))
    tAB = ray_hit(np.repeat(A[None], n, 0), dA, B, 2 * r)
    limA = np.minimum(rangeA, exit_dist(np.repeat(A[None], n, 0), dA, r))
    chain = hitA & (tAB < limA)
    post = (loc + np.where(cut > 0, 90, -90) + rng.normal(0, CUE_POST_SIG, n)) % 360
    post = np.where(np.abs(cut) < 3, loc, post)                        # 正面撞：母球幾乎停住，給一點往前
    if kind == "carom":                                                # caption 寫母球偏出去撞 B：第二個目標的吸附
        toB = angof(B[None] - Pc)
        post = np.where(rng.random(n) < P_SNAP_B, toB + rng.normal(0, 5, n), post)
    dP = u(post); rangeP = CUE_POST_MED * np.exp(rng.normal(0, CUE_POST_LOGSIG, n)) * np.where(np.abs(cut) < 3, 0.2, 1)
    tPB = ray_hit(Pc, dP, B, 2 * r)
    carom = hitA & ~chain & (tPB < np.minimum(rangeP, exit_dist(Pc, dP, r)))
    # B 的方向：碰撞時的連心線 + 雜訊
    QA = A[None] + dA * np.where(np.isfinite(tAB), tAB, 0)[:, None]
    QP = Pc + dP * np.where(np.isfinite(tPB), tPB, 0)[:, None]
    locB = np.where(chain, angof(B[None] - QA), angof(B[None] - QP))
    dirB = (locB + rng.normal(0, B_SIG, n)) % 360
    if capB is not None:
        dirB = np.where(rng.random(n) < P_CAP_B, (capB + rng.normal(0, CAP_B_SIG, n)) % 360, dirB)
    seq = chain | carom
    out = dict(p_hitA=float(hitA.mean()), p_seq=float(seq.mean()), p_chain=float(chain.mean()), p_carom=float(carom.mean()),
               mean_dirA=float(angof(u(dirA[hitA]).mean(0))) if hitA.any() else None,
               mean_dirB=float(angof(u(dirB[seq]).mean(0))) if seq.any() else None)
    if thA is not None:
        okA = np.abs(sd(dirA, thA)) <= TOL; okB = np.abs(sd(dirB, thB)) <= TOL
        out["p_full"] = float((seq & okA & okB).mean()); out["p_seqB"] = float((seq & okB).mean())
    return out


WORDS = {"to the right": 0, "to the upper right": 45, "toward the top of the frame": 90, "to the upper left": 135,
         "to the left": 180, "to the lower left": 225, "toward the bottom of the frame": 270, "to the lower right": 315}


def parse_caption(text_json):
    """從影片的 -text.json 讀 caption，抓出 A、B 的方向詞和打法。"""
    import json, os, re
    if not os.path.exists(text_json):
        return None, None, None
    c = json.load(open(text_json)); c = c if isinstance(c, str) else c.get("caption", str(c))
    mA = re.search(r"first, and the \w+ ball moves (to the [a-z ]+?|toward the [a-z ]+?frame)(?: and|\.)", c)
    mB = re.search(r"which moves (to the [a-z ]+?|toward the [a-z ]+?frame)\.", c)
    kind = "carom" if "glances off" in c else ("chain" if "and hits the" in c else None)
    return (WORDS.get(mA.group(1).strip()) if mA else None), (WORDS.get(mB.group(1).strip()) if mB else None), kind
