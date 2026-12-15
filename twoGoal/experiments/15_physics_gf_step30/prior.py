"""
15 第 3 步（只用 CPU）：每個場景的先驗 = P(順序成功 | 推的角度, caption 的 A 方向詞)，給第 4 步的 BO 當起點。

- 參數：第 2 步 leave-one-scene-out 的參數（這個場景自己的舊影片完全不用）。
- 不確定性：對「另外 7 個場景的影片」做 bootstrap（重抽 40 次）重估參數 → 每個動作的平均和標準差。
- 母球推歪：對推的角度做 σ_cue 的平均（同樣好的角度裡，推歪一點也還行的比較好）。
- 動作：角度 0–359°（1° 一格）× A 方向詞 8 個；caption 的 B 方向詞固定 = 使用者 θB 最接近的詞。
輸出：results/prior.json（每個場景的整張表）、results/prior.md、results/prior_<場景>.png（熱圖）
用法：goal-force/venv/bin/python twoGoal/experiments/15_physics_gf_step30/prior.py
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import physics as PH  # noqa: E402
import gf_rules as GR  # noqa: E402

ANG = np.arange(0, 360, 1.0); WORDS = sorted(PH.WORDS); NB = 40


def grid(P, sc):
    """(360, 8) 的 P(成功)，已對母球推歪平均。"""
    G = np.array([[GR.predict(P, sc, a, w) for w in WORDS] for a in ANG])
    s = P["sig_cue"]; k = np.arange(-int(3 * s), int(3 * s) + 1); w = np.exp(-0.5 * (k / s) ** 2); w /= w.sum()
    return np.stack([np.array([np.dot(w, G[(i + k) % 360, j]) for i in range(360)]) for j in range(len(WORDS))], 1)


def main():
    rng = np.random.default_rng(0); out = {}
    for sc in PH.SCENES_ORDER:
        others = [r for r in GR.ROWS if r["scene"] != sc]
        mean_fit = grid(GR.fit(others), sc)
        boots = np.stack([grid(GR.fit([others[i] for i in rng.integers(0, len(others), len(others))]), sc) for _ in range(NB)])
        out[sc] = dict(p=mean_fit.round(4).tolist(), sd=boots.std(0).round(4).tolist())
        print(sc, "max", mean_fit.max().round(3), flush=True)
    json.dump(dict(angles=ANG.tolist(), words=WORDS, scenes=out), open(os.path.join(HERE, "results", "prior.json"), "w"))
    report(out)


def top_actions(sc, p, sd, n=5):
    """先驗最高的幾個動作（同一個方向詞、角度差 < 8° 的只留一個）。"""
    S = PH.scene(sc); idx = np.dstack(np.unravel_index(np.argsort(-p, axis=None), p.shape))[0]; res = []
    for i, j in idx:
        a, w = ANG[i], WORDS[j]
        if any(w == r["word"] and abs(PH.sdiff(a, r["angle"])) < 8 for r in res): continue
        ph = PH.first_collision(S, a)
        res.append(dict(angle=float(a), word=int(w), p=float(p[i, j]), sd=float(sd[i, j]), b=ph["b"],
                        mode=GR.bbin(ph["b"]), loc=ph.get("loc")))
        if len(res) >= n: break
    return res


def heatmap(sc, p, caA, cv2):
    """橫軸推的角度（1 px = 0.5°... 每度 3 px），縱軸 8 個方向詞；顏色 = P（0 → 最高）。白線 = 瞄準 A 中心。"""
    cw, rh, left, top = 3, 28, 190, 30
    img = np.full((top + rh * 8 + 40, left + 360 * cw + 20, 3), 255, np.uint8)
    v = (np.clip(p / max(p.max(), 1e-6), 0, 1) * 255).astype(np.uint8)
    col = cv2.applyColorMap(v.T[::-1].repeat(rh, 0).repeat(cw, 1), cv2.COLORMAP_VIRIDIS)
    img[top:top + rh * 8, left:left + 360 * cw] = col
    for k, w in enumerate(WORDS[::-1]):
        cv2.putText(img, PH.WORDS[w], (5, top + rh * k + 19), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    for a in range(0, 361, 45):
        cv2.putText(img, str(a), (left + a * cw - 8, top + rh * 8 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    x = left + int(round(caA)) * cw; cv2.line(img, (x, top), (x, top + rh * 8), (255, 255, 255), 1)
    cv2.putText(img, f"{sc}: prior P(success), push angle (x) x caption A word (y); max {p.max():.2f}; white line = aim at A center",
                (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    cv2.imwrite(os.path.join(HERE, "results", f"prior_{sc}.png"), img)


def report(out):
    import cv2
    names = {"aim": "瞄準", "graze": "擦過", "miss": "錯過"}
    L = ["# 15 第 3 步：每個場景的先驗（`prior.py`）", "",
         "- P = 先驗的順序成功機率（只用另外 7 個場景的規律，已對母球推歪 σ 7° 平均）；sd = bootstrap 40 次的標準差（規律本身的不確定性）。",
         "- 「可以試的範圍」= P ≥ 最高值的一半的動作佔多少（角度 × 8 個方向詞）。", "",
         "| 場景 | 類型 | 先驗最高 | 角度 | caption A | 打法 | 可以試的範圍 | 排除（P < 0.05） |", "|---|---|---|---|---|---|---|---|"]
    tops = {}
    for sc in PH.SCENES_ORDER:
        p, sd = np.array(out[sc]["p"]), np.array(out[sc]["sd"]); t = top_actions(sc, p, sd); tops[sc] = t
        L.append(f"| {sc} | {dict(chain='接力', carom='開侖', bank='撞邊（bank）')[PH.scene(sc)['kind']]} | {t[0]['p']:.2f} ± {t[0]['sd']:.2f} | {t[0]['angle']:.0f}° | "
                 f"{PH.WORDS[t[0]['word']]} | {names[t[0]['mode']]}（b {t[0]['b']:.2f}） | {np.mean(p >= p.max() / 2) * 100:.1f}% | {np.mean(p < 0.05) * 100:.0f}% |")
    L += ["", "## 每個場景先驗最高的 5 個動作", ""]
    for sc in PH.SCENES_ORDER:
        S = PH.scene(sc)
        L += [f"### {sc}（{dict(chain='接力', carom='開侖', bank='撞邊（bank）')[S['kind']]}；caption B = {PH.WORDS[PH.nearest_word(S['thB'])]}）", "",
              "| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |", "|---|---|---|---|---|---|---|"]
        for t in tops[sc]:
            L.append(f"| {t['angle']:.0f}° | {PH.WORDS[t['word']]} | {names[t['mode']]} | {t['b']:.2f} | {'—' if t['loc'] is None else round(t['loc'])} | {t['p']:.2f} | {t['sd']:.2f} |")
        L.append("")
        heatmap(sc, np.array(out[sc]["p"]), PH.ang(S["A"] - S["C"]), cv2)
    L += ["熱圖：`results/prior_<場景>.png`（橫軸推的角度，縱軸 caption 的 A 方向詞，白虛線 = 瞄準 A 中心）。"]
    open(os.path.join(HERE, "results", "prior.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--report":
        report(json.load(open(os.path.join(HERE, "results", "prior.json")))["scenes"])
    else:
        main()
