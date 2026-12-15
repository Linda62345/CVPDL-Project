"""
15 第 2 步（只用 CPU）：從第 1 步的資料表（results/gf_table.json）量出「Goal Force 怎麼動」的少數規律，
每個參數都用 leave-one-scene-out（算某個場景用的參數，只用另外 7 個場景的影片），不偷看那個場景自己的結果。
使用者的成功判斷只用來檢查，不拿來估參數；參數只用追蹤到的每一段動作。

模型（每一段一個小規律，跟場景無關，都用相對方向）：
 1. 母球方向 = 推的方向 + 誤差（σ_cue）。
 2. 碰到 A 的機率，依打點 |b|：瞄準（< 1）、擦過（1–2.5）、錯過（≥ 2.5）。
 3. A 被撞後的方向（混合分布：幾個「跟著走」的成分 + 亂走）：
    瞄準、物理和 caption 一致（差 ≤ 30°）：跟著兩者的中間走，或亂走；
    瞄準、不一致：跟物理、跟 caption，或亂走；
    擦過：跟 caption，或亂走。
    「跟著」= 差 ≤ 45°；跟著時的誤差 σ_A。
 4. 開侖，母球撞 A 後：沿物理切線、沿原本推的方向，或亂走（σ_C）。
 5. 第二段：撞 A 的球（接力 A、開侖母球）的方向在 B 的容許角度內（asin(2r / 距離)）→ B 被撞的機率；不在 → 另一個機率。
比例都用 Beta(1, 1)（加 1 平滑）；σ 用 2 支虛擬影片的 30° 當弱先驗（資料少時不會變成 0）。

P(順序成功 | 場景, 角度, caption) = P(碰 A) × P(第二段)，第二段對方向分布積分。
檢查（leave-one-scene-out）：用其他 7 個場景的參數預測這個場景每支舊影片，和實際比（AUC、每個場景的平均）。
輸出：results/gf_rules.md、results/params_loso.json（每個場景用的參數 + 全部 8 個場景一起估的參數）
用法：goal-force/venv/bin/python twoGoal/experiments/15_physics_gf_step30/gf_rules.py
"""
import json, os, sys
from math import erf, sqrt
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import physics as PH  # noqa: E402

ROWS = json.load(open(os.path.join(HERE, "results", "gf_table.json")))
FOLLOW = 45.0; AGREE = 30.0; SIG0, N_SIG0 = 30.0, 2
sd = PH.sdiff
Phi = lambda x: 0.5 * (1 + erf(x / sqrt(2)))


def cmean(a, b):
    return PH.ang(PH.uvec(a) + PH.uvec(b))


def bbin(b):
    return "aim" if abs(b) < 1 else ("graze" if abs(b) < 2.5 else "miss")


def label(r):
    """檢查用的答案：使用者判斷優先，沒看過的用自動的順序判斷。"""
    if r["user"] == "success": return 1
    if r["user"] in ("fail", "near_miss"): return 0
    return r["seq_ok"]


# ---------- 每一支影片：A 方向屬於哪個成分 ----------
def a_case(r):
    """回傳 (情況, 成分, 誤差)；不能用的回傳 None。"""
    if not (r["A_contact"] and r["A_moved"] and r["dirA"] is not None and r["capA"] is not None): return None
    m = bbin(r["b"])
    if m == "aim" and r["loc"] is not None:
        if abs(sd(r["loc"], r["capA"])) <= AGREE:
            e = sd(r["dirA"], cmean(r["loc"], r["capA"]))
            return ("agree", "follow" if abs(e) <= FOLLOW else "other", e)
        ep, ec = sd(r["dirA"], r["loc"]), sd(r["dirA"], r["capA"])
        if abs(ep) <= FOLLOW and abs(ep) <= abs(ec): return ("disagree", "phys", ep)
        if abs(ec) <= FOLLOW: return ("disagree", "cap", ec)
        return ("disagree", "other", None)
    if m == "graze":
        ec = sd(r["dirA"], r["capA"])
        return ("graze", "cap" if abs(ec) <= FOLLOW else "other", ec)
    return None


def c_case(r):
    """母球撞 A 後的方向屬於哪個成分（接力、開侖都算）。"""
    if not r["A_contact"] or r["cue_after"] is None: return None
    m = "aim" if (bbin(r["b"]) == "aim" and r["cue_after_phys"] is not None) else "graze"
    et = sd(r["cue_after"], r["cue_after_phys"]) if m == "aim" else None
    es = sd(r["cue_after"], r["angle"])
    if et is not None and abs(et) <= FOLLOW and abs(et) <= abs(es): return (m, "tangent", et)
    if abs(es) <= FOLLOW: return (m, "straight", es)
    return (m, "other", None)


def second_case(r):
    """第二段：A 或母球（任一顆）撞 A 後的實際方向在不在各自往 B 的容許角度內；答案用「順序對」。"""
    if not r["A_contact"]: return None
    inA = r["dirA"] is not None and r["A_moved"] and abs(sd(r["dirA"], r["toB_A"])) <= r["tol_A"]
    inC = r["cue_after"] is not None and abs(sd(r["cue_after"], r["toB_C"])) <= r["tol_C"]
    return (bool(inA or inC), r["seq_ok"])


# ---------- 估參數 ----------
def frac(cnt, keys):
    tot = sum(cnt.get(k, 0) for k in keys) + len(keys)
    return {k: (cnt.get(k, 0) + 1) / tot for k in keys}


def sigma(errs):
    e = np.asarray([x for x in errs if x is not None], float)
    return float(np.sqrt((np.sum(e ** 2) + N_SIG0 * SIG0 ** 2) / (len(e) + N_SIG0))), len(e)


def fit(rows):
    P = {}
    ec = np.abs([sd(r["dirC"], r["angle"]) for r in rows if r["dirC"] is not None])
    P["sig_cue"], P["n_cue"] = float(np.median(ec) / 0.6745), len(ec)        # 用中位數估（少數追蹤錯誤的離群值不影響）
    P["cue_outlier"] = float(np.mean(ec > 20))
    P["hitA"] = {}
    for m in ("aim", "graze", "miss"):
        rs = [r for r in rows if bbin(r["b"]) == m]
        P["hitA"][m] = dict(p=(sum(r["A_contact"] for r in rs) + 1) / (len(rs) + 2), n=len(rs), k=sum(r["A_contact"] for r in rs))
    cases = [c for c in map(a_case, rows) if c]
    comps = dict(agree=["follow", "other"], disagree=["phys", "cap", "other"], graze=["cap", "other"])
    P["A"] = {}
    for k, keys in comps.items():
        cs = [c for c in cases if c[0] == k]; cnt = {}
        for c in cs: cnt[c[1]] = cnt.get(c[1], 0) + 1
        P["A"][k] = dict(frac=frac(cnt, keys), n=len(cs), counts=cnt)
    P["sig_A"], P["n_sig_A"] = sigma([c[2] for c in cases if c[1] != "other"])
    cc = [c for c in map(c_case, rows) if c]
    P["C"] = {}
    for m, keys in (("aim", ["tangent", "straight", "other"]), ("graze", ["straight", "other"])):
        cs = [c for c in cc if c[0] == m]; cnt = {}
        for c in cs: cnt[c[1]] = cnt.get(c[1], 0) + 1
        P["C"][m] = dict(frac=frac(cnt, keys), n=len(cs), counts=cnt)
    P["sig_C"], P["n_sig_C"] = sigma([c[2] for c in cc if c[1] != "other"])
    sc = [c for c in map(second_case, rows) if c]
    for inside in (True, False):
        s = [c[1] for c in sc if c[0] == inside]
        P["B_in" if inside else "B_out"] = dict(p=(sum(s) + 1) / (len(s) + 2), n=len(s), k=int(sum(s)))
    return P


# ---------- 預測 ----------
def p_within(mu, sig, target, tol):
    e = sd(mu, target)
    return Phi((tol - e) / sig) - Phi((-tol - e) / sig)


def predict(P, sc, angle, capA):
    """P(順序成功)。capA = caption 的 A 方向詞（角度）。"""
    S = PH.scene(sc); ph = PH.first_collision(S, angle); m = bbin(ph["b"])
    if ph["B_first"] or abs(ph["off"]) >= 90: return 0.0      # 母球先撞 B，或 A 在母球後面
    pA = P["hitA"][m]["p"]
    if m == "miss": return pA * P["B_out"]["p"]          # 錯過還是可能被吸過去；第二段當成「不在容許內」
    Pc = PH.contact_point(S, angle, ph)
    toA, tolA = PH.bank_target(S) if S["kind"] == "bank" else PH.to_B(S, "chain")    # bank：A 要往使用者的箭頭（撞邊再到 B）
    toC, tolC = PH.to_B(S, "carom", Pc)
    sA, sC = P["sig_A"], P["sig_C"]
    # A 的方向（混合分布）
    if m == "aim":
        if abs(sd(ph["loc"], capA)) <= AGREE:
            f = P["A"]["agree"]["frac"]; compA = [(f["follow"], cmean(ph["loc"], capA)), (f["other"], None)]
        else:
            f = P["A"]["disagree"]["frac"]; compA = [(f["phys"], ph["loc"]), (f["cap"], capA), (f["other"], None)]
        f = P["C"]["aim"]["frac"]; compC = [(f["tangent"], ph["cue_after"]), (f["straight"], angle), (f["other"], None)]
    else:
        f = P["A"]["graze"]["frac"]; compA = [(f["cap"], capA), (f["other"], None)]
        f = P["C"]["graze"]["frac"]; compC = [(f["straight"], angle), (f["other"], None)]
    pin = lambda comps, sig, to, tol: sum(w * (p_within(mu, sig, to, tol) if mu is not None else 2 * tol / 360) for w, mu in comps)
    pA_in, pC_in = pin(compA, sA, toA, tolA), pin(compC, sC, toC, tolC)
    p_any = 1 - (1 - pA_in) * (1 - pC_in)                 # A 或母球，任一顆往 B 走
    return float(pA * (p_any * P["B_in"]["p"] + (1 - p_any) * P["B_out"]["p"]))


def auc(y, p):
    y = np.asarray(y); p = np.asarray(p); pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0: return None
    return float(((pos[:, None] > neg[None]).sum() + 0.5 * (pos[:, None] == neg[None]).sum()) / (len(pos) * len(neg)))


def main():
    scenes = PH.SCENES_ORDER
    PL = {sc: fit([r for r in ROWS if r["scene"] != sc]) for sc in scenes}
    PALL = fit(ROWS)
    json.dump(dict(loso=PL, all=PALL), open(os.path.join(HERE, "results", "params_loso.json"), "w"), indent=1)
    ev = [r for r in ROWS if r["capA"] is not None]
    pred = {id(r): predict(PL[r["scene"]], r["scene"], r["angle"], r["capA"]) for r in ev}

    f2 = lambda x: f"{x:.2f}"
    L = ["# 15 第 2 步：Goal Force 怎麼動（`gf_rules.py`，資料 = 第 1 步的 68 支）", "",
         "- 參數都用 **leave-one-scene-out**：算某個場景用的參數，只用另外 7 個場景的影片。下面「全部」欄是 8 個場景一起估的（只用來看規律，不拿來規劃）。",
         "- 估參數只用追蹤到的動作；使用者的成功判斷只用在最後的檢查。比例加 1 平滑；σ 有 30° 的弱先驗。", ""]
    # 問題 1
    L += ["## 問題 1：母球照推的方向走嗎？", "",
          f"- 誤差 σ = **{PALL['sig_cue']:.1f}°**（{PALL['n_cue']} 支，用中位數 ÷ 0.6745 估；誤差 > 20° 的 {PALL['cue_outlier'] * 100:.0f}%）；leave-one-scene-out 的範圍 {min(PL[s]['sig_cue'] for s in scenes):.1f}–{max(PL[s]['sig_cue'] for s in scenes):.1f}°。", "",
          "| 打點 | 影片 | 碰到 A | P（加 1 平滑） |", "|---|---|---|---|"]
    for m, name in (("aim", "瞄準 |b| < 1"), ("graze", "擦過 1 ≤ |b| < 2.5"), ("miss", "錯過 |b| ≥ 2.5")):
        h = PALL["hitA"][m]; L.append(f"| {name} | {h['n']} | {h['k']} | {f2(h['p'])} |")
    # 問題 2
    L += ["", "## 問題 2：A 被撞後往哪走？", "", "「跟著」= 實際方向和那個方向差 ≤ 45°。", "",
          "| 情況 | 影片 | 跟物理和 caption 的中間 | 跟物理 | 跟 caption | 都不跟 |", "|---|---|---|---|---|---|"]
    A = PALL["A"]
    L.append(f"| 瞄準，物理和 caption 一致（≤ 30°） | {A['agree']['n']} | {A['agree']['counts'].get('follow', 0)} | — | — | {A['agree']['counts'].get('other', 0)} |")
    L.append(f"| 瞄準，不一致 | {A['disagree']['n']} | — | {A['disagree']['counts'].get('phys', 0)} | {A['disagree']['counts'].get('cap', 0)} | {A['disagree']['counts'].get('other', 0)} |")
    L.append(f"| 擦過（母球被吸過去） | {A['graze']['n']} | — | — | {A['graze']['counts'].get('cap', 0)} | {A['graze']['counts'].get('other', 0)} |")
    L += ["", f"- 跟著走時的誤差 σ_A = **{PALL['sig_A']:.1f}°**（{PALL['n_sig_A']} 支）。"]
    L += ["- 擦過的影片來自哪些場景：" + "、".join(sorted({r['scene'] for r in ROWS if a_case(r) and a_case(r)[0] == 'graze'}))]
    # 問題 3 + 開侖
    C = PALL["C"]
    L += ["", "## 問題 3：母球撞 A 後往哪走？（接力、開侖都算）", "",
          "| 打點 | 影片 | 沿物理切線 | 沿原本方向 | 都不是 |", "|---|---|---|---|---|",
          f"| 瞄準 | {C['aim']['n']} | {C['aim']['counts'].get('tangent', 0)} | {C['aim']['counts'].get('straight', 0)} | {C['aim']['counts'].get('other', 0)} |",
          f"| 擦過 | {C['graze']['n']} | — | {C['graze']['counts'].get('straight', 0)} | {C['graze']['counts'].get('other', 0)} |",
          "", f"- σ_C = {PALL['sig_C']:.1f}°（{PALL['n_sig_C']} 支）。"]
    # 第二段
    L += ["", "## 第二段：A 或母球（任一顆）往 B 走，B 就會被撞嗎？（碰到 = 2.6r，和 08 驗證器同一個定義）", "",
          "| A 或母球的實際方向 | 影片 | 順序對（B 被撞） |", "|---|---|---|",
          f"| 在 B 的容許角度內 | {PALL['B_in']['n']} | {PALL['B_in']['k']} |",
          f"| 不在 | {PALL['B_out']['n']} | {PALL['B_out']['k']} |"]
    # 檢查
    y = [label(r) for r in ev]; p = [pred[id(r)] for r in ev]
    L += ["", "## 檢查：用其他 7 個場景學到的規律，預測這個場景的舊影片", "",
          f"- {len(ev)} 支（caption 有方向詞的）；答案 = 使用者判斷，沒看過的用自動順序判斷。成功 {sum(y)} 支。",
          f"- 全部合起來的 AUC = **{auc(y, p):.2f}**（0.5 = 亂猜）。", "",
          "| 場景 | 影片 | 實際成功 | 預測的平均 | 場景內 AUC | 預測最高的那支成功嗎 |", "|---|---|---|---|---|---|"]
    for sc in scenes:
        rs = [r for r in ev if r["scene"] == sc]; yy = [label(r) for r in rs]; pp = [pred[id(r)] for r in rs]
        a = auc(yy, pp); top = yy[int(np.argmax(pp))]
        L.append(f"| {sc} | {len(rs)} | {sum(yy)} | {np.mean(pp):.2f} | {'—' if a is None else f2(a)} | {top} |")
    L += ["", "## 每個場景用的參數（leave-one-scene-out）", "",
          "| 拿掉的場景 | σ_cue | 碰 A：瞄準 / 擦過 | A 一致時跟著 | 不一致：物理 / caption | 擦過：跟 caption（影片數） | σ_A | 開侖瞄準：切線 / 原方向 | σ_C | B：容許內 / 外 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for sc in scenes:
        q = PL[sc]
        L.append(f"| {sc} | {q['sig_cue']:.1f} | {f2(q['hitA']['aim']['p'])} / {f2(q['hitA']['graze']['p'])} | {f2(q['A']['agree']['frac']['follow'])} | "
                 f"{f2(q['A']['disagree']['frac']['phys'])} / {f2(q['A']['disagree']['frac']['cap'])} | {f2(q['A']['graze']['frac']['cap'])}（{q['A']['graze']['n']}） | "
                 f"{q['sig_A']:.1f} | {f2(q['C']['aim']['frac']['tangent'])} / {f2(q['C']['aim']['frac']['straight'])} | {q['sig_C']:.1f} | "
                 f"{f2(q['B_in']['p'])} / {f2(q['B_out']['p'])} |")
    open(os.path.join(HERE, "results", "gf_rules.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
