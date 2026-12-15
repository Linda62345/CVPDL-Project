"""
16 共用：場景、caption（沿用 15 的寫法）、追蹤 / 量方向 / 提早動 / 切幀 / 接影片 / 往下預測。
座標：影像座標（像素，y 向下，832×480）；角度：0° = 右、90° = 上（逆時針）。
追蹤用 08 的 track_multi、onset（和 15 的提早動檢查同一套）。
"""
import csv, json, os, re, sys
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
from verifier import track_multi, onset  # noqa: E402

W, H = 832, 480
FPS = 15
CONTACT = 2.6     # 「碰到」= 球心距離 < 2.6r（08 的 A_contact）
EARLY_R = 4.0     # 被撞的球開始動時，撞它的球離它 > 4r（或撞它的球沒動）= 提早動（15 驗證過：使用者判成功的最遠 3.1r）
MEAS_SKIP, MEAS_K = 5, 10   # 被撞的球開始動之後跳過 5 幀（碰撞當下追蹤會抖、偶爾兩顆球互換），再用 10 幀量方向，切在第 15 幀
EARLY_B_R = 8.0   # B 提早動（一次生成的影片離線測：4r 會誤殺 11 pair pool7（7.1r），8r 不會）
_SUMM = {s["name"]: s for s in json.load(open(os.path.join(EXP, "01_baseline", "scenes_summary.json")))}
_P7 = {p["scene"]: p for p in json.load(open(os.path.join(EXP, "07_plan_v2", "plans.json")))}
# 使用者 12/09：pool5 是開侖、pool3 是 A 撞邊反彈再撞 B（bank）；其他照 07 的 user_kind
KIND = {"pool5": "carom", "pool3": "bank"}
ORDER = ["pool7", "pool4", "pool6b", "pool5", "pool8", "pool2", "pool1", "pool3"]
WORDS = {0: "to the right", 45: "to the upper right", 90: "toward the top of the frame", 135: "to the upper left",
         180: "to the left", 225: "to the lower left", 270: "toward the bottom of the frame", 315: "to the lower right"}


def ang(v):
    return float(np.degrees(np.arctan2(-v[1], v[0])) % 360)


def uvec(a):
    return np.array([np.cos(np.radians(a)), -np.sin(np.radians(a))])


def sdiff(a, b):
    return float((a - b + 180) % 360 - 180)


def word(th):
    return WORDS[min(WORDS, key=lambda w: abs(sdiff(w, th)))]


def scene(sc):
    s = _SUMM[f"{sc}_arrowA_goal"]; p = _P7[sc]
    return dict(name=sc, C=np.array(s["C"], float), A=np.array(s["A"], float), B=np.array(s["B"], float), r=float(p["r_px"]),
                kind=KIND.get(sc, p["user_kind"]), thA=float(p["goal_A"]), thB=float(p["goal_B"]))


# ---------------- caption（15 的寫法，拆成各段；使用者 12/10 確認過每個場景的句子） ----------------
_RE_CHAIN = re.compile(r"and the (.+?) moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame) and hits the (.+?), which moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)\.")
_RE_CAROM = re.compile(r"and the (.+?) moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)\. Then the (.+?) glances off and hits the (.+?), which moves (?:to the (?:upper |lower )?(?:right|left)|toward the (?:top|bottom) of the frame)\.")


def names(sc):
    """11 的主 caption 裡的球名：(母球, A, B, 開頭到碰撞句之前, 碰撞句之後的結尾)。"""
    cap = next(csv.DictReader(open(os.path.join(EXP, "11_wm_plan", "data", f"{sc}_main.csv"))))["caption"]
    m = _RE_CHAIN.search(cap); cue = None
    if m: a, b = m.group(1), m.group(2)
    else:
        m = _RE_CAROM.search(cap); a, cue, b = m.group(1), m.group(2), m.group(3)
    if cue is None: cue = re.search(r"The (.+?) hits the ", cap).group(1)
    head, tail = cap[:m.start()], cap[m.end():]
    return cue, a, b, head, tail


def caption(sc, stage, thA=None, thB=None, emph=None):
    """stage 1：母球撞 A（A 往 thA）；stage 2：接力 A 撞 B / 開侖 母球撞 B / bank A 撞邊；stage 3（bank）：A 從桌邊去撞 B。
    emph：反思時加的一句（放在碰撞句前面）。"""
    cue, a, b, head, tail = names(sc); kind = scene(sc)["kind"]; tail = tail.strip()
    tail = (" " + tail) if tail else ""
    i = head.index(f"The {cue} hits the ")
    pre = head[:i]; hit = head[i:]                          # hit = "The cue ball hits the red ball ... first, "
    if stage == 1:
        s = pre + (emph + " " if emph else "") + f"The {cue} rolls toward the {a}, and the {a} stays still until the {cue} reaches it. " \
            + hit + f"and the {a} moves {word(thA)}." + tail
        return s.replace("  ", " ")
    ex = (emph + " ") if emph else ""
    if stage == 2 and kind == "chain":
        s = ex + f"The {a} keeps rolling {word(thA)} toward the {b}, and the {b} stays still until the {a} reaches it. The {a} hits the {b}, which moves {word(thB)}."
    elif stage == 2 and kind == "carom":
        s = ex + f"The {cue} glances off the {a} and rolls toward the {b}, and the {b} stays still until the {cue} reaches it. The {cue} hits the {b}, which moves {word(thB)}."
    elif stage == 2 and kind == "bank":
        s = ex + f"The {a} moves {word(thA)} and bounces off the cushion."
    else:
        s = ex + f"The {a} rolls away from the cushion toward the {b}, and the {b} stays still until the {a} reaches it. The {a} hits the {b}, which moves {word(thB)}."
    return s + tail


# ---------------- 追蹤和量測 ----------------
def track(video, starts, r):
    tr = track_multi(video, [np.asarray(p, float) for p in starts], r)
    return None if tr is None else [np.asarray(t, float) for t in tr]


def heading(p, i0, k=MEAS_K, skip=0):
    i0 = min(i0 + skip, len(p) - 2)
    j = min(i0 + k, len(p) - 1)
    d = p[j] - p[i0]
    return (ang(d) if np.linalg.norm(d) > 3 else None), float(np.linalg.norm(d))


def early(p_hit, p_tgt, r, thr=EARLY_R):
    """被撞的球（p_tgt）是不是在撞它的球（p_hit）到之前就自己動了。回傳 (early, 距離/r, 撞的球開始動, 被撞的球開始動)。"""
    oh, ot = onset(p_hit), onset(p_tgt)
    if ot < 0: return False, None, oh, ot
    d = float(np.linalg.norm(p_hit[ot] - p_tgt[ot]) / r)
    return bool(oh < 0 or oh >= ot or d > thr), round(d, 2), oh, ot


def contact_frame(p, q, r, upto):
    """upto 幀以前（含）兩顆球最近的那幀；沒碰到（> 2.6r）回傳 -1。"""
    upto = min(upto, len(p) - 1)
    d = np.linalg.norm(p[:upto + 1] - q[:upto + 1], axis=1)
    i = int(np.argmin(d))
    return (i if d[i] < CONTACT * r else -1), float(d[i] / r)


def ray_hit(P, th, B, r):
    """從 P 沿 th 走，會不會碰到 B（球心距離 < 2.6r）；會的話回傳 B 被撞的方向（等質量：連心線）和走的距離。"""
    u = uvec(th); d = B - P; t = float(d @ u); perp = abs(float(u[0] * d[1] - u[1] * d[0]))
    if t <= 0 or perp >= CONTACT * r: return None
    pc = min(perp, 1.9 * r)                                  # 2r 到 2.6r 之間（Goal Force 會吸過去）當成擦到
    s = t - np.sqrt(4 * r * r - pc * pc); Pc = P + u * s
    return dict(thB=ang(B - Pc), dist=float(s), perp_r=round(perp / r, 2))


def bounce_frame(p, i0, min_turn=40.0, k=4):
    """A 從 i0 開始動之後，方向第一次轉超過 min_turn 度的那幀（撞邊反彈）；沒有回傳 -1。"""
    h0, _ = heading(p, i0, k)
    if h0 is None: return -1
    for i in range(i0 + k, len(p) - k):
        h, dist = heading(p, i, k)
        if h is not None and dist > 4 and abs(sdiff(h, h0)) > min_turn: return i
    return -1


# ---------------- 影格 ----------------
def frames(video):
    vc = cv2.VideoCapture(video); out = []
    while True:
        ok, f = vc.read()
        if not ok: break
        out.append(f)
    return out


def save_frame(video, i, path):
    fs = frames(video); cv2.imwrite(path, fs[min(i, len(fs) - 1)]); return path


def stitch(parts, out):
    """parts = [(影片, 從第幾幀, 到第幾幀（含）)]；後一段的第 0 幀就是前一段的切點，所以後段從第 1 幀接。"""
    fs = []
    for v, a, b in parts:
        f = frames(v); fs += f[a:(b + 1 if b is not None else len(f))]
    wr = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for f in fs: wr.write(f)
    wr.release(); return out, len(fs)
