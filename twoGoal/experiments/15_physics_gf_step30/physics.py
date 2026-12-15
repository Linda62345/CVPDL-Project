"""
15 共用：場景（01 的位置、07 的半徑和目標）+ 物理的第一次碰撞（2D 等質量彈性碰撞，和 07 / 10 的模擬器同一套；
不算碰邊，因為 Goal Force 從來不演碰邊）+ caption 方向詞。
座標：影像座標（像素，y 向下）；角度：0° = 右、90° = 上（逆時針）。
"""
import json, os, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
H = 480
SCENES_ORDER = ["pool1", "pool2", "pool3", "pool4", "pool5", "pool6b", "pool7", "pool8"]
_SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
_PLANS = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}

WORDS = {0: "to the right", 45: "to the upper right", 90: "toward the top of the frame", 135: "to the upper left",
         180: "to the left", 225: "to the lower left", 270: "toward the bottom of the frame", 315: "to the lower right"}
_W2A = {v: k for k, v in WORDS.items()}
_PH = re.compile(r"moves (to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)")


# 使用者 12/09 更正：pool5 是開侖（母球撞 A 後再去撞 B）；pool3 是 A 撞邊反彈後再去撞 B（bank）。其他照 07 的 user_kind。
KIND_OVERRIDE = {"pool5": "carom", "pool3": "bank"}


def scene(sc):
    s = _SUMM[f"{sc}_arrowA_goal"]; p = _PLANS[sc]
    return dict(name=sc, C=np.array(s["C"], float), A=np.array(s["A"], float), B=np.array(s["B"], float), r=float(p["r_px"]),
                kind=KIND_OVERRIDE.get(sc, p["user_kind"]), thA=float(p["goal_A"]), thB=float(p["goal_B"]))


def bank_target(S):
    """bank（A 撞邊反彈再撞 B）：A 該走的方向 = 使用者的 θA（箭頭指向的那個邊）；容許角度用整條路徑長
    （A → 沿 θA 到畫面邊框 → B）算 asin(2.6r / 長度)。照片裡的桌邊不是畫面邊框，所以反彈點只是估計，方向以使用者的箭頭為準。"""
    A, B, r = S["A"], S["B"], S["r"]; u = uvec(S["thA"])
    ts = [t for t in ((0 - A[0]) / u[0] if u[0] < 0 else None, (832 - A[0]) / u[0] if u[0] > 0 else None,
                      (0 - A[1]) / u[1] if u[1] < 0 else None, (H - A[1]) / u[1] if u[1] > 0 else None) if t is not None]
    W = A + u * min(ts); L = np.linalg.norm(W - A) + np.linalg.norm(B - W)
    return S["thA"], float(np.degrees(np.arcsin(min(1.0, CONTACT * r / max(L, CONTACT * r)))))


_RE_CHAIN = re.compile(r"and the (.+?) moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame) and hits the (.+?), which moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)\.")
_RE_CAROM = re.compile(r"and the (.+?) moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)\. Then the (.+?) glances off and hits the (.+?), which moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)\.")


def caption_for(sc, wA, wB, wait=False):
    """11 main 的句子（球的名字、場景描述不變），依場景類型改寫碰撞的那一句，A、B 的方向詞換成 wA、wB（角度）。
    接力：A moves … and hits B；開侖：A moves …. Then the cue ball glances off and hits B；bank：A moves …, bounces off the cushion, and hits B。"""
    import csv as _csv
    cap = next(_csv.DictReader(open(os.path.join(EXP, "11_wm_plan", "data", f"{sc}_main.csv"))))["caption"]
    kind = scene(sc)["kind"]; m = _RE_CHAIN.search(cap); cue = None
    if m: a, b = m.group(1), m.group(2)
    else:
        m = _RE_CAROM.search(cap); a, cue, b = m.group(1), m.group(2), m.group(3)
    if cue is None:
        cue = re.search(r"The (.+?) hits the ", cap).group(1)
    A, Bw = WORDS[wA], WORDS[wB]
    new = {"chain": f"and the {a} moves {A} and hits the {b}, which moves {Bw}.",
           "carom": f"and the {a} moves {A}. Then the {cue} glances off and hits the {b}, which moves {Bw}.",
           "bank": f"and the {a} moves {A}, bounces off the cushion, and hits the {b}, which moves {Bw}."}[kind]
    out = cap[:m.start()] + new + cap[m.end():]
    if wait:   # caption v2（12/09，目標力的 A 常在母球撞到前就自己動）：多一句「A 在母球撞到之前都不動」
        i = out.index(f"The {cue} hits the ")
        out = out[:i] + f"The {cue} rolls toward the {a}, and the {a} stays still until the {cue} reaches it. " + out[i:]
    return out


def ang(v):
    return float(np.degrees(np.arctan2(-v[1], v[0])) % 360)


def uvec(a):
    return np.array([np.cos(np.radians(a)), -np.sin(np.radians(a))])


def sdiff(a, b):
    return float((a - b + 180) % 360 - 180)


def nearest_word(th):
    return min(WORDS, key=lambda w: abs(sdiff(w, th)))


def caption_dirs(cap):
    """caption 裡「moves 後面」的方向詞：(A 的角度, B 的角度)，沒有就是 None。"""
    m = [_W2A[x] for x in _PH.findall(cap)]
    return (m[0] if len(m) > 0 else None), (m[1] if len(m) > 1 else None)


def first_collision(S, phi):
    """推的角度 phi → 物理的第一次碰撞。
    b：瞄準線離 A 中心的距離 ÷ 2r（|b| < 1 才會撞到）；loc：撞擊時的連心線 = A 被撞後的方向；
    cue_after：母球撞 A 後的方向（切線，等質量彈性碰撞）；Pc：撞擊時母球的位置；toB：撞 A 的球（接力 = A、開侖 = 母球）往 B 要走的方向；
    tol：要撞到 B 能容許的角度誤差 asin(2r / 距離)；B_first：母球會不會先撞到 B。"""
    C, A, B, r = S["C"], S["A"], S["B"], S["r"]
    u = uvec(phi); dCA = A - C; t = float(dCA @ u); perp = float(u[0] * dCA[1] - u[1] * dCA[0])
    b = -perp / (2 * r)                       # 正 = A 在瞄準線右邊（以推的方向看）
    out = dict(b=round(b, 3), hit=bool(t > 0 and abs(b) < 1), off=round(sdiff(phi, ang(dCA)), 2))
    dB = B - C; tB = float(dB @ u); pB = float(u[0] * dB[1] - u[1] * dB[0])
    out["B_first"] = bool(tB > 0 and abs(pB) < 2 * r and (not out["hit"] or tB < t))
    if not out["hit"]:
        return out
    s = t - np.sqrt(max(4 * r * r - perp * perp, 0)); Pc = C + u * s
    loc = ang(A - Pc); n = uvec(loc)
    tang = u - (u @ n) * n
    cue_after = ang(tang) if np.linalg.norm(tang) > 1e-6 else None
    out.update(loc=round(loc, 2), cue_after=None if cue_after is None else round(cue_after, 2), Pc=Pc.round(1).tolist())
    return out


CONTACT = 2.6   # 「碰到」= 球心距離 < 2.6r（和 08 驗證器的 A_contact 同一個定義；Goal Force 的球會互相吸過去）


def to_B(S, kind=None, Pc=None):
    """往 B 的方向和容許角度。kind = chain：從 A 出發；carom：從撞擊點的母球（Pc）出發。"""
    kind = kind or S["kind"]
    P = S["A"] if kind == "chain" else (np.asarray(Pc) if Pc is not None else S["C"])
    d = np.linalg.norm(S["B"] - P)
    return ang(S["B"] - P), float(np.degrees(np.arcsin(min(1.0, CONTACT * S["r"] / max(d, CONTACT * S["r"])))))


def contact_point(S, phi, ph=None):
    """撞擊時母球的位置：瞄準 = 物理的撞擊點；擦過 / 錯過 = A 旁邊（沿 C→A 退 2r）。"""
    ph = ph or first_collision(S, phi)
    if ph.get("Pc") is not None: return np.array(ph["Pc"])
    return S["A"] - 2 * S["r"] * (S["A"] - S["C"]) / np.linalg.norm(S["A"] - S["C"])


EARLY_R = 4.0   # A 開始動的那幀，母球離 A 超過 4 個半徑（或母球根本沒動）= A 提早動。使用者判成功的目標力影片最遠是 3.1r（07 B1v2 pool4）


def early_A(video, S):
    """A 是不是在母球撞到之前就自己動了。回傳 (early, 距離/r, 母球開始動的幀, A 開始動的幀)；A 沒動 → early = False。"""
    import sys as _s; _s.path.insert(0, os.path.join(EXP, "08_verify_loop"))
    from verifier import track_multi, onset
    pc, pa, _ = track_multi(video, [S["C"], S["A"], S["B"]], S["r"])
    oc, oa = onset(pc), onset(pa)
    if oa < 0: return False, None, oc, oa
    d = float(np.linalg.norm(pc[oa] - pa[oa]) / S["r"])
    return bool(oc < 0 or oc >= oa or d > EARLY_R), round(d, 2), oc, oa
